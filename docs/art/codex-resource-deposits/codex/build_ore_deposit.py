"""Ore Deposit | Blender 5.3.1, no external assets.
Run in this folder with blender -b --factory-startup --python build_ore_deposit.py
The atlas is baked directly in UV space. All coordinates are in game tiles.
"""
import bpy
from mathutils import Vector as V
from mathutils.noise import fractal, noise
from math import atan2, pi, tau, sin, cos, exp, floor, sqrt, hypot, radians
from pathlib import Path
import sys, struct, json, random, subprocess, time

HERE = Path.cwd()
MODEL = HERE/'ore_deposit.glb'
NAMES = ['Full','TwoThirds','OneThird','Empty']
W = 2048
SEED = 39071
start = time.monotonic()
def log(*msg):
    print('%5.1fs' % (time.monotonic()-start), *msg, flush=True)
def clamp(a):
    return min(1.,max(0.,a))
def mix(x,y,a):
    return x+(y-x)*a
def blend(c,d,a):
    return (mix(c[0],d[0],a),mix(c[1],d[1],a),mix(c[2],d[2],a))
def byte(x):
    return int(0 if x<0 else 255 if x>255 else x)

# UV rectangles in texels, measured from lower left. All sampling stays within
# an inset gutter, except that the borehole patches bleed into their own margins.
FLOORS = [((i%2)*720,(i//2)*720,720,720) for i in range(4)]
WALL = (0,1440,1256,608)
STONE = (1256,1440,792,608)
CAP = (1440,0,608,608)
FINES = (1440,608,608,416)
IRON, OXIDE, BLACK, SHALE, PAINT, RUST, STEEL, RUBBER, OAK, CHALK, BORE, SLATE = range(12)
PATCH = [(1440+152*(i%4),1024+136*(i//4),152,136) for i in range(12)]
# The swatch colours include a sun-bleached surface film.
PAL = [(111,59,38),(140,76,47),(62,59,54),(121,111,95),
       (150,126,77),(102,75,54),(90,85,72),(53,49,45),
       (151,127,93),(176,154,125),(155,137,112),(96,90,80)]
RES = 229
pixels = bytearray(W*W*3)
ink = random.Random(42187)
def put(x,y,col,k=0):
    i=(y*W+x)*3
    pixels[i]=byte(col[0]+k)
    pixels[i+1]=byte(col[1]+k)
    pixels[i+2]=byte(col[2]+k)
def tint(i,c,a):
    pixels[i]=int(mix(pixels[i],c[0],a))
    pixels[i+1]=int(mix(pixels[i+1],c[1],a))
    pixels[i+2]=int(mix(pixels[i+2],c[2],a))

def dab(x,y,rx,ry,c,opacity=1,fall=1.6,angle=0):
    # Elliptical mineral flecks, gravel, shadows and weathering.
    u,v=cos(angle),sin(angle)
    dx,dy=abs(u*rx)+abs(v*ry),abs(u*ry)+abs(v*rx)
    for j in range(max(0,int(y-dy)),min(W,int(y+dy)+1)):
        for i in range(max(0,int(x-dx)),min(W,int(x+dx)+1)):
            f=((u*(i-x)+v*(j-y))/rx)**2+((v*(i-x)-u*(j-y))/ry)**2
            if f<1:
                tint(3*(j*W+i),c,opacity*min(1,(1-f)*fall))
def stroke(p,q,width,c,a=1,grain=0.1):
    x,y=p
    u,v=q[0]-x,q[1]-y
    d=1/max(u*u+v*v,.01)
    r=width*.5+.6
    for j in range(max(0,int(min(y,q[1])-r)),min(W,int(max(y,q[1])+r)+1)):
        for i in range(max(0,int(min(x,q[0])-r)),min(W,int(max(x,q[0])+r)+1)):
            h=clamp(((i-x)*u+(j-y)*v)*d)
            b=(i-x-h*u)**2+(j-y-h*v)**2
            if b<r*r:
                tint(3*(W*j+i),c,a*min(1,r-sqrt(b))*(1-grain*ink.random()))

def fracture(x,y,ang,length,thickness,rect,depth=1,shade=.65):
    ox,oy,w,h=rect
    direction=ang
    while length>0:
        if not (ox+6<x<ox+w-6 and oy+6<y<oy+h-6): break
        d=min(length,ink.uniform(3,15))
        ang=mix(ang,direction,.24)+ink.uniform(-.51,.51)
        nx,ny=x+d*cos(ang),y+d*sin(ang)
        if not (ox+4<nx<ox+w-4 and oy+4<ny<oy+h-4): break
        sw=thickness*ink.uniform(.48,1.22)
        stroke((x+1,y+1),(nx+1,ny+1),sw*.88,(215,191,157),shade*.67,.4)
        stroke((x,y),(nx,ny),sw,(31,26,22),shade,.21)
        if depth and length>14 and ink.random()<.22:
            fracture(nx,ny,ang+ink.choice([-1,1])*ink.uniform(.36,1.2),
                     length*.48,sw*.7,rect,depth-1,shade*.82)
        x,y=nx,ny
        length-=d
        thickness*=.963

def speckle(rect,n,scale,cols):
    x0,y0,w,h=rect
    for _ in range(n):
        x=ink.uniform(x0+5,x0+w-5)
        y=ink.uniform(y0+5,y0+h-5)
        s=.4+scale*ink.random()**3
        ang=ink.uniform(-pi,pi)
        k=s*ink.uniform(.46,1)
        c=ink.choice(cols)
        dab(x+.28*s,y-.3*s,s*1.32,k*1.28,(41,33,26),.63,1.8,ang)
        dab(x,y,s,k,c,.9,3,ang)
        if s>1.35:
            dab(x-.22*s,y+.26*s,s*.64,k*.42,(222,198,159),.42,2,ang)
def lithology(rect):
    x0,y0,w,h=rect
    rich=rect==WALL
    flat=rect==CAP
    for y in range(h):
        for x in range(w):
            f=fractal((x*.012,y*.012,2.17),.78,2.07,5)
            m=fractal((x*.049,y*.049,6.51),.71,2.1,4)
            s=noise((x*.47,y*.47,3.4))
            # Cross bedding, lenses, and the darker undercuts of sediment beds.
            z=y+f*17+5*m+30*sin(x*.006)+x*(.16 if not flat else -.38)
            k=f*24+m*29+s*19+ink.uniform(-12,12)
            k+=clamp((-m-.28)*4)*(-12)
            if not flat:
                t=noise((x*.006,z*.082,3.1))
                k+=23*t+10*sin(z*.13)+5*sin(z*1.05)
                if (z+3*t)%63<2.8: k-=26
                if (z+3*t)%63<1: k+=47
            else:
                k+=noise((x*.018,z*.13,2.78))*9
            c=(148,131,106) if flat else ((143,123,99) if rich else (130,119,103))
            if rich:
                # Two irregular ferruginous horizons, small offshoots, isolated
                # copper-carbonate crusts along the margins, and dark magnetite.
                v=y+29*f+8*m+s*2+48*sin(.007*x+1.4)+.094*x
                gap=abs((v+15)%239-115)
                width=26+25*noise((x*.013,y*.004,6))+6*m
                g=min(gap-width,abs((v-.19*x+42*f)%256-141)-6-m*5)
                a=clamp(.94-.027*g)
                c=blend(c,(139,78,47),a*.91)
                c=blend(c,(93,49,34),clamp(.77-.072*g))
                c=blend(c,(56,53,49),clamp((width*.55-gap+9*m)*.28))
                bloom=noise((x*.027,y*.032,4.3))+.34*m
                c=blend(c,(78,104,80),clamp((bloom-.43)*6)*clamp(1-abs(g-15)*.043))
                if abs(g-3)<1.8: k+=21
            put(x+x0,y+y0,c,k)
    for _ in range(int(w*h/4800)):
        x,y=ink.randrange(10,w-10)+x0,ink.randrange(10,h-10)+y0
        fracture(x,y,ink.uniform(0,6.28) if flat else ink.choice([.25,1.23,1.76,2.8])+ink.uniform(-.3,.3),
                 ink.uniform(18,140),ink.uniform(.66,2.3),rect)
    speckle(rect,int(w*h/115),1.45,[(84,70,56),(169,147,119),(205,182,150)])
    if flat:
        # One hot-spalled, smoke-stained cap, used only for recently cut beds.
        x,y=x0+441,y0+440
        for r in range(82,6,-7):
            dab(x+ink.uniform(-4,4),y+ink.uniform(-6,6),r*1.27,r,(38,32,28),.159,1)
        for _ in range(47):
            a=ink.uniform(0,tau)
            r=ink.uniform(21,104)
            stroke((x,y),(x+r*cos(a),y+r*sin(a)),ink.uniform(2,9),(38,32,27),.31,.91)
            if r>64:
                fracture(x,y,a,r*1.45,ink.uniform(1.3,3.8),rect,1,.85)
        for _ in range(540):
            a,r=ink.uniform(0,tau),ink.uniform(0,88)
            dab(x+r*cos(a),y+r*sin(a),ink.uniform(.4,2.4),1.2,
                ink.choice([(27,23,22),(55,48,44),(191,169,143)]),.76)
def stock():
    x0,y0,w,h=FINES
    for y in range(h):
        for x in range(w):
            a=fractal((x*.027,y*.027,.42),.85,2.1,5)
            m=noise((x*.23,y*.23,2.1))
            c=blend((67,54,48),(130,66,39),clamp(.75+1.5*a))
            put(x+x0,y+y0,c,15*a+35*m+ink.uniform(-18,18))
    speckle(FINES,13800,3.1,[(60,55,52),(143,74,42),(94,51,37),(157,91,60),(81,65,52)])
    for i,rect in enumerate(PATCH):
        x0,y0,w,h=rect
        for y in range(h):
            for x in range(w):
                a=fractal((x*.034,y*.034,2.56+i),.8,2.09,4)
                m=noise((x*.24,y*.24,2.81))
                k=a*29+m*21+ink.uniform(-12,12)
                c=PAL[i]
                if i in (PAINT,RUST,STEEL):
                    c=blend(c,(88,56,38),clamp((a+.21*m-.23)*9))
                    k*=.84
                if i==OAK: k+=24*noise((x*.023,y*.6,.3))
                if i==RUBBER: k=k*.46+(7 if y%11<2 else 0)
                if i==BORE:
                    r=hypot(x-76,y-68)+3*a+1.5*m
                    if r<42: c=(176,151,116)
                    if r<30:
                        c=blend((24,20,19),(85,68,51),clamp(.095*(r-21)+.03*(y-68)))
                        k*=.36
                put(x0+x,y0+y,c,k)
        if i>=8:
            for j in range(8):
                for l in range(152):
                    offset=3*((y0+h+j)*W+x0+l)
                    pixels[offset:offset+3]=pixels[offset-W*3:offset-W*3+3]
        if i in (PAINT,STEEL,RUST,OAK):
            for _ in range(55):
                x=ink.randrange(x0+4,x0+w-36)
                y=ink.randrange(y0+5,y0+h-6)
                stroke((x,y),(x+ink.uniform(2,29),y+ink.uniform(-2,2)),.8,
                       ink.choice([(53,45,39),(222,198,141)]),.54,.65)
        elif i!=BORE:
            for _ in range(9):
                fracture(x0+ink.randrange(5,146),y0+ink.randrange(5,130),ink.uniform(0,tau),60,1.2,rect,0,.48)

def ground_uv(stage,x,y):
    x0,y0,w,h=FLOORS[stage]
    return x0+360+RES*x, y0+360+RES*y

def quarry_floor(stage):
    rect=FLOORS[stage]
    x0,y0,w,h=rect
    # Cut platform and dusty feathered edge. The radial boundary is also
    # disturbed by low-frequency noise so the apron does not look painted on.
    for y in range(h):
        for x in range(w):
            u,v=(x-360)/RES,(y-360)/RES
            a=fractal((x*.011,y*.011,.3),.81,2.03,5)
            b=fractal((x*.087,y*.087,6.7),.75,2.04,3)
            r=hypot(u,v)+a*.19+b*.047
            f=clamp((r-1.02)*2.9)
            c=blend((119,101,82),(165,143,110),f)
            if stage<3:
                c=blend(c,(98,61,43),clamp((.97-.125*stage-r)*2.6)*.74)
            else:
                c=blend(c,(78,72,64),clamp((1.13-r)*3.77))
            k=18*a+17*b+ink.uniform(-14,14)+6*noise((x*.35,y*.35,1.2))
            put(x+x0,y+y0,c,k)
    def uv(r,t,angle,bend=0):
        a=angle+bend*(r-.48)
        return ground_uv(stage,r*cos(a)-t*sin(a),r*sin(a)+t*cos(a))
    def cut(a,r1,r2,width,bend,offset,opacity):
        c=(177,151,114) if stage!=3 else (126,114,97)
        d=(58,44,33) if stage!=3 else (43,38,32)
        length=r2-r1
        for i in range(54):
            t=offset+ink.uniform(-.5,.5)*width
            lo=r1+ink.uniform(-.02,.13)*length
            hi=r2-ink.random()**2*.74*length
            mid=(lo+hi)/2
            col=ink.choice((c,c,d))
            weight=ink.uniform(.08,.21)*opacity
            wd=ink.uniform(.64,5)
            for p,q in ((lo,mid),(mid,hi)):
                stroke(uv(p,t,a,bend),uv(q,t,a,bend),wd,col,weight,.64)
        for j in range(6):
            t=offset+(j/5-.5)*width
            lo=r1+ink.uniform(-.023,.043)
            hi=r2+ink.uniform(-.07,.04)
            for dt,col in ((-.009,c),(0,d)):
                for l in range(4):
                    p,q=mix(lo,hi,l/4),mix(lo,hi,(l+1)/4)
                    stroke(uv(p,t+dt,a,bend),uv(q,t+dt,a,bend),ink.uniform(1.2,3.1),
                           col,opacity*ink.uniform(.45,.89),.49)
    # Swept tyre ruts. Keep the shallow grooves and the heavier lugs separate.
    def pass_pair(a,start,end,curve,opacity):
        for side in (-1,1):
            offs=.307*side
            def path(r,t=0):
                return uv(r,offs+t,a,curve)
            for i in range(29):
                p=mix(start,end,i/29)
                q=mix(start,end,(i+1)/29)
                for off,wd,c,k in [(0,34,(78,62,46),.12),(.068,3,(209,182,142),.36),
                                   (-.064,3,(185,154,114),.38),(.052,2.6,(51,42,34),.45),
                                   (-.055,2,(53,41,31),.55),(0,6,(54,42,33),.38)]:
                    stroke(path(p,off),path(q,off),wd,c,k*opacity,.52)
            r=start
            while r<end:
                k=opacity*ink.uniform(.69,1)*clamp((end+.02-r)*8)*clamp((r+.08-start)*8)
                for s in (-1,1):
                    rr=r+(.013 if s==1 else 0)
                    stroke(path(rr,.062*s),path(rr+.024,.009*s),4.9,(206,178,136),.48*k,.45)
                    stroke(path(rr-.009,.062*s),path(rr+.013,.009*s),4.1,(42,34,29),.95*k,.36)
                r+=.047
    for _ in range(4+stage*2):
        a=ink.uniform(0,tau)
        cut(a,.22,ink.uniform(.67,1.24),ink.uniform(.14,.36),ink.uniform(-.22,.22),0,.52)
    routes=[(-1.24,.44,1.41,-.19,.95),(-2.69,.46,1.37,.14,1),
            (.93,.49,1.38,-.14,.83),(-1.88,.32,1.32,.19,.85),
            (-.32,.11,1.33,-.19,.82),(2.62,.03,1.29,.08,.82)]
    if stage==3:
        routes=[(-1.16,.72,1.41,-.19,.95),(-2.69,.60,1.37,.14,.86),
                (.93,.60,1.38,-.14,.66),(-1.88,.68,1.32,.19,.59)]
    for a,start,end,curve,opacity in reversed(routes[:stage+2]):
        pass_pair(a,start-.1*stage,end,curve,opacity)
    for a,t in [(-1.08,.04),(-2.45,-.06),(.6,-.05),(-1.43,-.17),(-2.92,.09)][:stage+2]:
        cut(a,.29 if stage==3 else .37-.134*stage,ink.uniform(.69,.95),ink.uniform(.2,.32),.13,t,.65 if stage==3 else .84)
    if stage==3:
        dab(x0+367,y0+359,180,164,(71,64,56),.57,1.28)
        for j in range(3):
            cut(-.86,-.67+j*.094,.67-.1*j,.214,.072,(j-1)*.245,.74)
    speckle(rect,9700,2.1,[(98,84,70),(121,104,88),(138,117,94),(188,168,141)])
    for _ in range(420):
        a=ink.uniform(0,tau)
        r=ink.uniform(.8,1.45)
        x,y=uv(r,0,a)
        s=ink.uniform(.7,3.5)
        dab(x,y,s,s*.8,(55,46,35),.69)
        dab(x-.4*s,y+.4*s,.83*s,.69*s,(171,153,126),.79)

# Ground contact and loose grains are rasterised after placement, before saving.
def contacts(stage,imprints):
    for x,y,s,t,ang,c,k in imprints:
        u,v=ground_uv(stage,x,y)
        dab(u,v,s*RES,t*RES,c,k,1.12,ang)
    if stage<3:
        for x,y,s,t,ang,c,k in imprints:
            if c!=(89,46,29): continue
            for _ in range(10):
                u,v=ground_uv(stage,x+ink.gauss(0,s*.74),y+ink.gauss(0,t*.74))
                l=ink.uniform(1,3.5)
                if abs(u-(FLOORS[stage][0]+360))>345 or abs(v-(FLOORS[stage][1]+360))>345: continue
                dab(u,v,l,l*.7,ink.choice([PAL[IRON],PAL[BLACK],PAL[OXIDE]]),.89,3,ink.uniform(0,tau))

def bake(maps):
    log('Baking shared UV atlas')
    for rect in (CAP,WALL,STONE):
        lithology(rect)
    stock()
    for stage,imprints in enumerate(maps):
        log('Painting',NAMES[stage])
        quarry_floor(stage)
        contacts(stage,imprints)
    # Blender reads uncompressed 24-bit BGR Targa without any external codec.
    raw=HERE/'_ore_bake.tga'
    jpg=HERE/'_ore_bake.jpg'
    pixels[0::3],pixels[2::3]=pixels[2::3],pixels[0::3]
    raw.write_bytes(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,W,W,24,0)+pixels)
    tex=bpy.data.images.load(str(raw))
    assert tex.size[:]==(W,W)  # load pixels before redirecting the data-block
    tex.file_format='JPEG'
    tex.filepath_raw=str(jpg)
    tex.save(quality=88)
    bpy.data.images.remove(tex)
    raw.unlink()
    tex=bpy.data.images.load(str(jpg))
    tex.name='Quarry'
    tex.pack()
    jpg.unlink()
    log('JPEG packed',tex.packed_file.size)
    return tex

# Construction toolkit. Face-corner UVs are in atlas pixels until finalisation.
# A scalar tint on the vertices shadows overhangs, contacts and fracture joints.
rng=random.Random()
def rr(a,b):
    return rng.uniform(a,b)
def xy(x,y,z=0):
    return V((x,y,z))
Z=xy(0,0,1)
def radial(a):
    return xy(cos(a),sin(a))
def swatch(i):
    x,y,w,h=PATCH[i]
    return x+76,y+68
def area_uv(pts,rect,scale):
    co=sum(pts,V())/len(pts)
    n=(pts[1]-pts[0]).cross(pts[-1]-pts[0]).normalized()
    v=(pts[1]-pts[0]).normalized()
    w=n.cross(v).normalized()
    uv=[((p-co).dot(v),(p-co).dot(w)) for p in pts]
    x,y,dx,dy=rect
    ax=max(abs(u) for u,v in uv)+.0001
    ay=max(abs(v) for u,v in uv)+.0001
    s=min((dx/2-6)/ax,(dy/2-6)/ay,scale)
    u0=x+rr(5+s*ax,dx-5-s*ax)
    v0=y+rr(5+s*ay,dy-5-s*ay)
    return [(u0+u*s,v0+v*s) for u,v in uv]

class Part:
    def __init__(self,stage):
        self.stage=stage
        self.pos=[]
        self.index={}
        self.faces=[]
        self.uv=[]
        self.mats=[]
        self.tint=[]
        self.imprints=[]
        self.count=0
    def add(self,p):
        k=tuple(p)
        if k not in self.index:
            self.index[k]=len(self.pos)
            self.pos.append(k)
        return self.index[k]
    def face(self,pts,tex=SHALE,tone=1.,mat=0,uv=None):
        if uv is None:
            uv=area_uv(pts,PATCH[tex],580)
        self.faces.append(tuple(self.add(p) for p in pts))
        self.uv.extend(uv)
        self.mats.append(mat)
        self.tint.extend(tone if isinstance(tone,(tuple,list)) else [tone]*len(pts))
        self.count+=len(pts)-2
    def shadow(self,x,y,a,b,angle=0,k=.64,c=(39,32,26)):
        # Keep stamps within the apron tile.
        a=min(a,1.55-max(abs(x),abs(y)))
        b=min(b,1.55-max(abs(x),abs(y)))
        if min(a,b)>.002:
            self.imprints.append((x,y,a,b,angle,c,k))
    def finish(self,par,materials):
        name=NAMES[self.stage]+'_Mine'
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.pos,[],self.faces)
        mesh.update()
        for mat in materials: mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',self.mats)
        tex=mesh.uv_layers.new(name='UVMap')
        tex.uv.foreach_set('vector',[v/W for pt in self.uv for v in pt])
        col=mesh.color_attributes.new(name='Weathering',type='BYTE_COLOR',domain='CORNER')
        col.data.foreach_set('color',[v for k in self.tint for v in (k,k,k,1)])
        mesh.color_attributes.active_color_index=0
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent=par
        mesh.calc_loop_triangles()
        assert len(mesh.loop_triangles)==self.count
        return obj

def platform(part):
    n=87
    rng.seed(347)
    edge=[]
    for j in range(n):
        a=tau*j/n
        r=1.377+.049*sin(7*a)+.051*sin(3*a+.61)+rr(-.052,.048)
        q=radial(a)*r
        edge.append(xy(max(-1.46,min(q.x,1.46)),max(-1.46,min(q.y,1.46)),.015))
    def face(pts,t):
        part.face(pts,tone=t,mat=1,uv=[ground_uv(part.stage,p.x,p.y) for p in pts])
    for j,b in enumerate(edge):
        a=edge[j-1]
        c,d=xy(a.x*1.009,a.y*1.009),xy(b.x*1.009,b.y*1.009)
        face([xy(0,0,.015),a,b],1)
        face([c,d,b,a],[.82,.82,1,1])
        face([d,c,xy(0,0,0)],.6)

def clast(part,x,y,z,r,tex,aspect=None,height=None,yaw=None,n=None):
    # Irregular split stone. The faulted flat top is sheared with respect to
    # the base. Stones embedded in the floor omit their buried bottom.
    if aspect is None: aspect=rr(.57,1.03)
    if height is None: height=r*rr(.63,1.39)
    if yaw is None: yaw=rr(0,tau)
    if n is None: n=rng.choice((4,4,5,5,6))
    t=radial(yaw)
    b=Z.cross(t)
    lo,hi=[],[]
    base=max(.001,z-height*.46)
    off=t*r*rr(-.32,.32)+b*r*rr(-.21,.21)
    u,v=rr(-.46,.46),rr(-.36,.36)
    s=rr(.4,.86)
    top=xy(x,y,z+.82*height)+off
    for j in range(n):
        a=tau*(j+rr(-.2,.2))/n
        f=rr(.88,1.12)
        d=(t*(r*cos(a))+b*(r*aspect*sin(a)))*f
        lo.append(xy(x,y,base)+d)
        d*=s*rr(.81,1.16)
        hi.append(top+d+Z*(d.dot(t)*u+d.dot(b)*v)*min(1,height/r))
    mat=2 if tex==BLACK else 0
    c=rr(.63,1)
    for j in range(n):
        p=[lo[j-1],lo[j],hi[j],hi[j-1]]
        part.face(p,tex,[c*.43,c*.43,c,c],mat)
    part.face(hi,tex,min(1,c+.09),mat)
    if base>.016:
        part.face(lo[::-1],tex,c*.42,mat)
    if z<.03:
        part.shadow(x,y,r*1.52,r*aspect*1.54,yaw,.57)
        if tex in (IRON,OXIDE,BLACK):
            part.shadow(x,y,r*2.15,r*1.95,yaw,.35,(89,46,29))

def drill_bench(part,cap,centers,ex,ey,capuv,tint):
    """Triangulate the cap around the holes, then line each socket with a
    chipped rim, shadowed walls and a dark floor. No coplanar decals."""
    from mathutils.geometry import tessellate_polygon
    loops=[cap]
    ox,oy=swatch(BORE)
    n=7
    rays=[(cos(-tau*i/n),sin(-tau*i/n)) for i in range(n)]
    def localuv(i,d):
        return (ox+d*rays[i][0],oy+d*rays[i][1])
    for p,r in centers:
        basis=[x*ex+y*ey for x,y in rays]
        rim=[p+u*r*(1.35+.12*sin(j*8.73+p.x*15)) for j,u in enumerate(basis)]
        middle=[p+u*r-.005*Z for u in basis]
        base=[q-Z*.048 for q in middle]
        loops.append(rim)
        for a,b,d1,d2 in [(rim,middle,42,31),(middle,base,29,6)]:
            for i in range(n):
                quad=[a[i-1],b[i-1],b[i],a[i]]
                uv=[localuv(i-1,d1),localuv(i-1,d2),localuv(i,d2),localuv(i,d1)]
                part.face(quad,tone=[.94,.69,.69,.94],uv=uv)
        part.face(base[::-1],tone=.38,uv=[localuv(i,6) for i in reversed(range(n))])
    pts=[p for loop in loops for p in loop]
    triangles=tessellate_polygon([[p.xy for p in loop] for loop in loops])
    assert len(triangles)==len(pts)+2*len(centers)-2
    area=0
    for i,j,k in triangles:
        a,b,c=pts[i],pts[j],pts[k]
        z=(b-a).cross(c-a).z
        if z<0: b,c=c,b
        tri=[a,b,c]
        area+=abs(z)
        part.face(tri,tone=tint,uv=[capuv(p) for p in tri])
    expected=sum(q[i-1].cross(q[i]).z for q in loops for i in range(len(q)))
    assert abs(expected-area)<.00001

def bench(part,cx,cy,angle,width,depth,height,beds,seed,holes=0,scar=False,rich=True,
          tilt=None,lean=(0,0)):
    """Joint-bounded sandstone with clipped corners, recessed bedding planes,
       unbroken ore horizons in the wall UVs and a tilted drill platform."""
    rng.seed(seed)
    t=radial(angle)
    b=Z.cross(t)
    c=xy(cx,cy)
    w,d=width*.5,depth*.5
    q=[(-1+rr(.2,.63),-1),(.55+rr(-.21,.28),-1),(1,-rr(.31,.82)),
       (rr(.74,1.07),rr(.32,.71)),(rr(.21,.69),1),(-rr(.44,.86),rr(.85,1.1)),
       (-rr(.92,1.09),rr(.29,.81)),(-rr(.9,1.1),-rr(.27,.76))]
    q=[(x*w*rr(.95,1.08),y*d*rr(.89,1.09)) for x,y in q]
    u,v=tilt or (rr(-.22,.22),rr(-.24,.24))
    lean=xy(*lean)
    def slope(x,y):
        return x*u+y*v
    n=len(q)
    progress=[0]
    for i in range(n):
        progress.append(progress[-1]+hypot(q[i][0]-q[i-1][0],q[i][1]-q[i-1][1]))
    rect=WALL if rich else STONE
    density=min((rect[2]-22)/progress[-1],495)
    ox=rect[0]+rr(11,rect[2]-progress[-1]*density-11)
    oz=rect[1]+rr(14,max(15,rect[3]-(height+.12)*500-15))
    def uvs(idx,p):
        return (ox+progress[idx]*density,oz+min(rect[1]+rect[3]-9-oz,500*p.z))
    prev=None
    part.shadow(cx,cy,width*.85,depth*.79,angle,.81)
    cuts=[.004]+[height*(i+rr(-.2,.2))/beds for i in range(1,beds)]+[height]
    for level in range(beds):
        h0,h1=cuts[level:level+2]
        shelf=rr(.93,1.06)*(1-.15*level/max(1,beds-1))
        if level==beds-1: shelf=.93
        inset=rr(.71,.96)
        base,edge,cap=[],[],[]
        for i,(x,y) in enumerate(q):
            def loc(size,h):
                return (c+(x*t+y*b)*size+Z*max(.002,h+slope(x,y)*size*clamp(h/.135))+
                        lean*(h/height))
            base.append(loc(shelf*rr(.94,1.13),h0 if level else .003))
            edge.append(loc(shelf*rr(.96,1.1),h1-(h1-h0)*rr(.066,.366)))
            cap.append(loc(shelf*inset*rr(.84,1.089),h1))
        def connect(low,high,k1,k2,kind):
            for j in range(n):
                pts=[low[j-1],low[j],high[j],high[j-1]]
                tone=rr(.84,1)
                shade=[tone*k1,tone*k1,tone*k2,tone*k2]
                uv=[uvs(l,p) for l,p in zip([j,j+1,j+1,j],pts)]
                if kind==1 and rng.random()<.38:
                    part.face(pts,CHALK,shade)
                elif kind==2:
                    part.face(pts,SLATE,shade)
                elif kind==0 and rng.random()<.41:
                    for indices,amt in [((0,1,2),.89),((0,2,3),1)]:
                        part.face([pts[l] for l in indices],tone=[shade[l]*amt for l in indices],
                                  uv=[uv[l] for l in indices])
                else:
                    part.face(pts,tone=shade,uv=uv)
        if prev is not None: connect(prev,base,.38,.47,2)
        connect(base,edge,.54,.96,0)
        connect(edge,cap,.88,1.,1)
        prev=cap
    origin=c+lean+Z*height
    uv0=V((441,440)) if scar else V((rr(145,270),rr(151,439)))
    scale=min(530,137/max(w,d))
    def capuv(p):
        l=p-origin
        return (CAP[0]+uv0.x+scale*l.dot(t),CAP[1]+uv0.y+scale*l.dot(b))
    # Locally the iron seam breaches the top of a broken shelf.
    if seed in (851,877,899,1034,846,907) and not scar:
        uv0=V((371 if seed%2 else 854,293 if seed%2 else 220))
        top_uv=[(uv0.x+scale*(p-origin).dot(t),WALL[1]+uv0.y+scale*(p-origin).dot(b)) for p in cap]
        part.face(cap,tone=.84,uv=top_uv)
    else:
        tone=.76+.22*((seed*73)%41)/41
        if holes:
            ex,ey=t+Z*u,b+Z*v
            sockets=[]
            for j in range(holes):
                x=(j/(holes-1)-.5)*width*.49
                y=(.28 if scar else -.11)*d+rr(-.007,.007)
                sockets.append((origin+ex*x+ey*y,min(.018,width/holes*.153)))
            drill_bench(part,cap,sockets,ex,ey,capuv,tone)
        else:
            part.face(cap,tone=tone,uv=[capuv(p) for p in cap])

    # Angular chips left on the cap at an open joint, clear of the line of holes.
    if width>.32:
        for j in range(5 if not scar else 7):
            x,y=rr(-.51,.51)*w,rr(.18,.49)*d*(-1 if scar else 1)
            a=origin+t*x+b*y+Z*slope(x,y)
            size=rr(.009,.032)
            clast(part,a.x,a.y,a.z,size,waste(),height=size*rr(.47,.86),n=4)

def cliff(part):
    stage=part.stage
    if stage==3: return
    # Each line is a fracture block, working from the western toe to the
    # eastern end. Mining first removes the inner bench, then the upper beds.
    blocks=[
    # azimuth, radius, chord, depth, heights, beds, bores, twist
    (173,1.226,.41,.318,(.24,.19,.089),2,0,-.19),
    (158,1.206,.46,.38,(.445,.28,.139),2,0,.13),
    (139,1.212,.63,.46,(.66,.473,.206),3,5,-.087),
    (119,1.205,.536,.465,(.836,.571,.245),3,4,.078),
    (99,1.193,.55,.46,(.704,.396,.157),3,0,.21),
    (80,1.221,.443,.367,(.417,.27,.103),2,0,-.09),
    (66,1.26,.28,.308,(.183,.14,.08),1,0,.16),
    (157,.969,.364,.30,(.196,.125,.071),1,0,-.3),
    (137,.946,.508,.378,(.37,.196,.115),2,0,.21),
    (114,.936,.449,.42,(.473,.256,.102),2,4,-.126),
    (91,.984,.424,.33,(.321,.153,.078),2,0,-.18),
    (126,.761,.28,.259,(.199,.126,.052),1,0,.47)]
    for i,(deg,r,w,d,heights,beds,holes,offset) in enumerate(blocks):
        a=radians(deg)
        step=0 if i<7 else stage
        r+=.057*step
        c=radial(a)*r
        scar=stage==1 and i in (2,9) or stage==2 and i in (3,4,8)
        rich=stage<2 or i in (2,3)
        bore_count=holes if (stage==0 or (stage==1 and i in (2,3,4,8))) else 0
        if stage==1 and i==3: bore_count=5
        if stage==1 and i==4: bore_count=4
        bench(part,c.x,c.y,a-pi/2+offset,w*(1-.08*step),d*(1-.12*step),
              heights[stage],max(1,beds-stage),884+i*15+stage*8,
              bore_count,scar,rich,tilt=(-.084,-.117) if i==3 else None,
              lean=(-.018,.004) if i==3 else (0,0))
    # Scoop face. Its middle section is lost in the first cut.
    if stage==0:
        bench(part,-.253,.288,.39,.447,.336,.411,2,851,0,False,True,tilt=(.32,.16))
        bench(part,.075,.335,-.14,.427,.323,.53,3,847,3,False,True)
        bench(part,.337,.248,-.69,.302,.251,.315,2,877,tilt=(-.24,.42))
        bench(part,-.372,.107,1.12,.28,.21,.198,1,427)
    if stage==1:
        bench(part,-.282,.32,.57,.38,.283,.315,2,856,3,True,True)
        bench(part,.055,.427,-.24,.357,.201,.178,1,846)
        bench(part,.328,.293,-.85,.31,.26,.235,1,870,0,True,True)
    if stage==2:
        bench(part,-.28,.324,.71,.287,.2,.129,1,897,0,True,False)
        bench(part,.083,.389,-.32,.34,.145,.086,1,822,0,True,False)

def ore_type():
    return rng.choice([IRON,IRON,OXIDE,OXIDE,OXIDE,BLACK,BLACK,IRON,SLATE])

def waste():
    return rng.choice([SHALE,SHALE,SHALE,CHALK,SLATE])

def stockpile(part,x,y,rx,ry,h,yaw,stones,seed):
    # A scooped granular fan. Interpolate the actual substrate triangles for
    # the clast beds so that even the outer skirt follows the uneven surface.
    rng.seed(seed)
    tang=radial(yaw)
    side=Z.cross(tang)
    big=rx>.3
    n=19 if big else 13
    rings=5 if big else 3
    slope=[rr(.83,1.12) for _ in range(n)]
    apex=xy(x,y,.015+h*.94)+side*ry*.19-tang*rx*.09
    curr=[apex]*n
    tris=[]
    def add(tr):
        uv=[(1744+434*(p.x-x),815+384*(p.y-y)) for p in tr]
        uv=[(max(1447,min(2041,u)),max(615,min(1017,v))) for u,v in uv]
        part.face(tr,tone=rr(.64,.99),uv=uv)
        tris.append(tr)
    for layer in range(1,rings+1):
        last=curr
        curr=[]
        for i in range(n):
            a=tau*i/n+rr(-.087,.087)
            r=layer/rings
            f=r*slope[i]*rr(.935,1.066)
            z=.009 if layer==rings else .015+h*(1-r**1.28)*rr(.83,1.04)
            curr.append(xy(x,y,z)+(cos(a)*rx*tang+sin(a)*ry*side)*f+
                        (side*ry*.19-tang*rx*.09)*(1-r))
        for i,p in enumerate(curr):
            add([last[i-1],curr[i-1],p])
            if layer>1: add([last[i-1],p,last[i]])
    part.shadow(x,y,rx*1.37,ry*1.39,yaw,.93,(67,38,27))
    # Scatter broken material with larger ore at the toe of the dig face.
    for j in range(stones):
        tr=rng.choice(tris[len(tris)//2:] if j%3==1 else tris)
        r=sqrt(rng.random())
        p=tr[0].lerp(tr[1].lerp(tr[2],rng.random()),r)
        radius=(rr(.022,.041) if j%3 else rr(.042,.081))*(1 if big else .69)
        radius*=min(1,max(.61,h*4.75))
        z=max(.015,p.z-.007)
        height=min(radius*rr(.65,1.22),.015+h*1.04-z)
        if j<5 and big: height*=1.1
        clast(part,p.x,p.y,z,radius,ore_type(),height=max(.014,height))

def heaps(part):
    i=part.stage
    if i==3:return
    for args in [
        [(.015,-.083,.568,.477,.373,-.15,157,250),
         (-.771,-.26,.267,.184,.155,-.62,28,258),
         (.622,.486,.241,.178,.149,.34,24,262),
         (.378,-.79,.208,.127,.109,-1.12,13,241)],
        [(-.064,-.025,.432,.329,.249,.29,90,251),
         (-.773,-.27,.188,.136,.099,-.68,17,260)],
        [(-.137,.043,.346,.236,.135,.41,52,252)]][i]:
        stockpile(part,*args)

def berm(part):
    # Excavated waste pushed to either side of the entrance. Give the lip a
    # steep inner edge, with a longer apron of discarded stone to the outside.
    rng.seed(239)
    for idx,(a0,a1,m) in enumerate([(28,233,47),(253,291,12),(308,348,10)]):
        prev=None
        for j in range(m+1):
            a=radians(mix(a0,a1,j/m))
            t=radial(a)
            f=min(1,(min(j,m-j)+.56)/3)
            h=(.106 if idx==0 else .078)*rr(.78,1.33)*f
            r=(1.066+.059*cos(6*a)+rr(-.075,.073))
            ridge=[]
            for off,z in [(-.25,.008),(-.085,h*.78),(.019,h),(.13,h*.54),(.275,.009)]:
                ridge.append(t*(r+off*rr(.75,1.2))+Z*max(.005,z*rr(.8,1.12)))
            if prev:
                for k in range(4):
                    for tri in ([prev[k],prev[k+1],ridge[k+1]],[prev[k],ridge[k+1],ridge[k]]):
                        part.face(tri,tone=rr(.65,.97),uv=area_uv(tri,STONE,417))
            prev=ridge
            for _ in range(rng.choice([2,3,4])):
                u=rr(-.16,.205)
                p=t*(r+u)+Z.cross(t)*rr(-.062,.062)
                z=max(.015,h*(.78-abs(u)*2.4))
                clast(part,p.x,p.y,z,rr(.024,.083),waste(),height=rr(.023,.062))
            part.shadow(t.x*r,t.y*r,.31,.17,a,.43)

def scatter(part):
    s=part.stage
    rng.seed(972)
    # Persistent fragments at the perimeter tie the four meshes to one site.
    for _ in range(100):
        a=rr(0,tau)
        r=rr(1.19,1.451)
        p=radial(a)*r
        clast(part,p.x,p.y,.015,min(1.482-r,.012+.043*rng.random()**3),waste())
    rng.seed(569+s)
    # Pale splinters and a few larger detached blocks around the bench.
    for _ in range([63,70,65,41][s]):
        a=radians(rr(54,188))
        r=rr(.646,1.048) if s<3 else rr(.763,1.279)
        p=radial(a)*r
        radius=rr(.023,.067) if rng.random()<.79 else rr(.074,.151)
        ore=rng.random()<[.31,.18,.055,0][s]
        clast(part,p.x,p.y,.016,radius,ore_type() if ore else waste())
    if s<3:
        for j in range([69,42,18][s]):
            a=rng.choice([-1.29,-2.89,.645,-.52]) + rng.gauss(0,.143)
            r=rr(.32,1.24)
            p=radial(a)*r
            clast(part,p.x,p.y,.015,rr(.013,.044),ore_type())
    for j in range([21,32,77,92][s]):
        p=radial(rr(0,tau))*rr(.54,1.34)
        clast(part,p.x,p.y,.015,.011+.041*rng.random()**2,waste())

def equipment(part):
    """One short, disused belt flight with a service hoist over its head drum."""
    rng.seed(9421)
    along=radial(1.02)
    across=Z.cross(along)
    def p(u,v,z):
        return xy(1.021,-.084,z)+along*u+across*v
    def tube(a,b,r,tex,steps=9,cap=None):
        k=(b-a).normalized()
        i=k.cross(Z if abs(k.z)<.83 else along).normalized()
        j=k.cross(i)
        dp=[r*(cos(tau*l/steps)*i+sin(tau*l/steps)*j) for l in range(steps)]
        lo=[a+d for d in dp]
        hi=[b+d for d in dp]
        for l in range(steps):
            part.face([lo[l-1],lo[l],hi[l],hi[l-1]],tex,rr(.76,.99),3)
        part.face(lo[::-1],cap if cap is not None else tex,.78,3)
        part.face(hi,cap if cap is not None else tex,.96,3)
    def beam(a,b,w,h,tex,axis=across):
        k=(b-a).normalized()
        if abs(axis.dot(k))>.99: axis=along
        up=k.cross(axis).normalized()
        side=up.cross(k).normalized()
        m=side*(w*.5)
        n=up*(h*.5)
        offs=[-m-n,m-n,m+n,-m+n]
        lo=[a+q for q in offs]
        hi=[b+q for q in offs]
        for j in range(4):
            part.face([lo[j-1],lo[j],hi[j],hi[j-1]],tex,rr(.76,1),3)
        part.face(lo[::-1],tex,.82,3)
        part.face(hi,tex,.91,3)
    def foot(x,y,a,b):
        q=p(x,y,0)
        part.shadow(q.x,q.y,a,b,1.02,.69)
    foot(0,0,.512,.185)
    def incline(u):
        return .144+.139*u
    def rail(u,v,dz=0):
        return p(u,v,incline(u)+dz)
    # Worn rubber upper and return runs and two exposed rollers.
    beam(rail(-.346,0,.029),rail(.346,0,.029),.161,.012,RUBBER)
    beam(rail(-.346,0,-.028),rail(.346,0,-.028),.157,.01,RUBBER)
    for u in [-.346,.346]:
        tube(rail(u,-.092),rail(u,.092),.032,STEEL,10,RUST)
        tube(rail(u,-.13),rail(u,.13),.012,RUST,7)
    for i in range(10):
        u=i*.066-.302
        beam(rail(u,-.076,.036),rail(u,.076,.036),.007,.006,STEEL)
    for sign in [-1,1]:
        v=.094*sign
        beam(rail(-.376,v),rail(.376,v),.018,.052,RUST)
        beam(rail(-.377,v,.023),rail(.377,v,.023),.024,.018,PAINT)
        for u in (-.278,.0,.254):
            beam(p(u,sign*.117,.013),rail(u,v,-.012),.023,.024,PAINT)
            beam(p(u-.05,sign*.117,.02),p(u+.05,sign*.117,.02),.035,.014,STEEL)
        for u,vv in ((-.277,0),(0,.254)):
            beam(p(u,.111*sign,.033),rail(vv,.101*sign,-.019),.012,.014,RUST)
        # Flared feed guides at the lower end.
        beam(rail(-.368,sign*.103,.066),rail(-.203,sign*.088,.055),.012,.062,PAINT)
    for u in [-.275,.255]:
        beam(p(u,-.121,.047),p(u,.121,.047),.021,.019,STEEL)
    # A-frame with sheave and winch. Two thin wire runs connect the drums.
    for v in (-.134,.134):
        for u in (.023,.325):
            beam(p(u,v,.023),p(.169,v,.314),.018,.021,PAINT)
        beam(p(-.013,v,.023),p(.356,v,.023),.038,.02,RUST)
    beam(p(.169,-.16,.313),p(.169,.16,.313),.028,.026,STEEL)
    tube(p(.169,-.017,.308),p(.169,.017,.308),.042,STEEL,11,RUST)
    tube(p(.169,-.012,.308),p(.169,.012,.308),.044,RUBBER,11)
    tube(p(.169,-.033,.308),p(.169,.033,.308),.011,PAINT,7)
    tube(rail(.346,-.192),rail(.346,-.118),.043,RUST,10,STEEL)
    for v in (-.191,-.132):
        tube(rail(.346,v-.004),rail(.346,v+.004),.05,PAINT,9)
    tube(p(.136,0,.336),rail(-.231,0,.051),.0037,STEEL,5)
    tube(p(.202,0,.336),rail(.34,0,.045),.0037,STEEL,5)
    # Service drums. The rolled hoops, bung and inset lid are separate faces.
    def drum(u,v,angle,coat,tipped=False):
        r=.066
        d=radial(angle) if tipped else Z
        a=p(u,v,.015 if not tipped else .081)
        if tipped: a-=d*.091
        foot(u,v,.137,.098)
        point=lambda h:a+d*h
        tube(a,point(.182),r,coat,12,STEEL)
        for h in (.008,.062,.124,.178):
            tube(point(h-.004),point(h+.003),r+.0035,RUST if coat!=RUST else STEEL,12)
        tube(point(.181),point(.184),.059,coat,12)
        off=(Z if tipped else radial(angle))*.038
        tube(point(.184)+off,point(.19)+off,.009,STEEL,7,RUBBER)
    drum(-.311,-.237,.74,PAINT)
    drum(-.143,-.258,1.4,RUST)
    drum(-.522,-.181,2.77,STEEL,True)
    for u,v,yaw,length,h in [(-.576,.112,.73,.386,.026),(-.692,.174,.85,.421,.028),
                              (-.61,.128,1.27,.364,.049),(-.822,.205,.32,.247,.028)]:
        c=p(u,v,h)
        t=along*cos(yaw)+across*sin(yaw)
        beam(c-t*length*.5,c+t*length*.5,.057,.022,OAK,Z.cross(t))
        part.shadow(c.x,c.y,length*.67,.063,1.02+yaw,.83)

def build():
    stages=[]
    for i,name in enumerate(NAMES):
        p=Part(i)
        platform(p)
        cliff(p)
        heaps(p)
        if i==3: berm(p)
        scatter(p)
        count=p.count
        equipment(p)
        stages.append(p)
        log(name,p.count,'triangles including',p.count-count,'for the gear',
            [(round(min(a),4),round(max(a),4)) for a in zip(*p.pos)])
        assert 4000<=p.count<=12000
        assert all(max(abs(x),abs(y))<=1.5 and 0<=z<=.92 for x,y,z in p.pos)
    return stages

MATERIALS={'Rock':(.88,0.),'Ground':(.94,0.),'Ore':(.64,.41),'Salvage':(.84,.084)}

def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def root_empty(name,par=None):
    obj=bpy.data.objects.new(name,None)
    obj.empty_display_size=.1
    bpy.context.collection.objects.link(obj)
    obj.parent=par
    return obj
def pbr(name,rough,metal):
    m=bpy.data.materials.new(name)
    m.use_backface_culling=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    return m,bs
def write_model(stages,tex):
    materials=[]
    for name,(rough,metal) in MATERIALS.items():
        m,bs=pbr(name,rough,metal)
        tree=m.node_tree
        node=tree.nodes.new('ShaderNodeTexImage')
        node.image=tex
        node.location=(-535,230)
        tree.links.new(node.outputs[0],bs.inputs['Base Color'])
        materials.append(m)
    root=root_empty('OreDeposit')
    for name,p in zip(NAMES,stages):
        p.finish(root_empty(name,root),materials)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(MODEL),export_format='GLB',
        export_yup=True,export_apply=True,export_materials='EXPORT',
        export_cameras=False,export_lights=False,export_animations=False,
        export_texcoords=True,export_normals=True,export_vertex_color='ACTIVE',
        export_image_format='JPEG',export_jpeg_quality=88,export_keep_originals=False)
    log('Exported',MODEL.name,MODEL.stat().st_size,'bytes')

def preview():
    """Render the reimport, after verification. The GLB is never written here."""
    sc=bpy.context.scene
    spacing=3.23
    left=-1.5*spacing+.81
    for i,name in enumerate(NAMES):
        bpy.data.objects[name].location.x=left+spacing*i
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.001))
    plane=bpy.context.object
    m,bs=pbr('Preview desert',.94,0)
    tree=m.node_tree
    uv=tree.nodes.new('ShaderNodeTexCoord')
    noise_node=tree.nodes.new('ShaderNodeTexNoise')
    noise_node.inputs['Scale'].default_value=2.62
    noise_node.inputs['Detail'].default_value=8.
    noise_node.inputs['Roughness'].default_value=.77
    tree.links.new(uv.outputs['Object'],noise_node.inputs[0])
    ramp=tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(.161,.111,.064,1)
    ramp.color_ramp.elements[1].color=(.505,.379,.229,1)
    tree.links.new(noise_node.outputs['Fac'],ramp.inputs['Fac'])
    tree.links.new(ramp.outputs['Color'],bs.inputs['Base Color'])
    plane.data.materials.append(m)
    bpy.ops.mesh.primitive_cube_add(size=1,location=(left-2.341,.016,.425))
    box=bpy.context.object
    box.dimensions=(.95,2.1,.85)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    box.rotation_euler.z=radians(-11)
    bevel=box.modifiers.new('Soft arris','BEVEL')
    bevel.width=.016
    bevel.segments=3
    m,bs=pbr('Preview truck envelope',.88,0)
    bs.inputs['Base Color'].default_value=(.356,.321,.252,1)
    box.data.materials.append(m)
    sc.world=bpy.data.worlds.new('Noon sky')
    bg=sc.world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value=(.83,.896,1,1)
    bg.inputs['Strength'].default_value=.55
    bpy.ops.object.light_add(type='SUN',location=(-4,-5,11))
    sun=bpy.context.object
    sun.data.energy=3.61
    sun.data.angle=radians(.75)
    sun.data.color=(1,.935,.838)
    sun.rotation_euler=xy(.46,.32,-1).to_track_quat('-Z','Y').to_euler()
    angle=radians(50)
    bpy.ops.object.camera_add(location=(0,-18*cos(angle),18*sin(angle)+.252),
                              rotation=(pi/2-angle,0,0))
    cam=bpy.context.object
    cam.data.type='ORTHO'
    cam.data.ortho_scale=15
    sc.camera=cam
    sc.render.engine='CYCLES'
    sc.cycles.samples=12
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=3
    sc.cycles.diffuse_bounces=2
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.seed=151
    sc.render.resolution_x=3840
    sc.render.resolution_y=890
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.filepath=str(HERE/'preview.png')
    sc.view_settings.view_transform='AgX'
    sc.view_settings.exposure=-.19
    sc.view_settings.look='AgX - Medium High Contrast'
    bpy.ops.render.render(write_still=True)

def triple(v):
    return ' × '.join('%.3f'%q for q in v)
def coords(v):
    return '('+', '.join('%.4f'%q for q in v)+')'
def approach(mesh):
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices], [f.vertices[:] for f in mesh.polygons], all_triangles=True)
    low=0
    samples=0
    for x in range(-130,131,2):
        for y in range(-130,131,2):
            if 60<hypot(x,y)<130:
                samples+=1
                hit=tree.ray_cast((x/100,y/100,1),(0,0,-1))[0]
                low+=int(hit is None or hit.z<=.2)
    return low/samples

def verify():
    clean()
    data=MODEL.read_bytes()
    magic,version,size,n,tag=struct.unpack_from('<4sIII4s',data)
    assert (magic,version,size,tag)==(b'glTF',2,len(data),b'JSON')
    glb=json.loads(data[20:20+n])
    log('GLB',size,'bytes')
    assert size<5_000_000
    assert len(glb['images'])==1 and all('uri' not in b for b in glb['buffers'])
    for item in glb['images']:
        assert 'bufferView' in item and 'uri' not in item
        assert item['mimeType']=='image/jpeg'
        buf=glb['bufferViews'][item['bufferView']]
        i=20+n+8+buf.get('byteOffset',0)
        assert data[i:i+2]==b'\xff\xd8'
        log('Embedded image',item,'no uri',buf['byteLength'],'bytes')
    assert not any(glb.get(k) for k in ('cameras','animations','lights','skins'))
    assert 'KHR_lights_punctual' not in glb.get('extensionsUsed',[])
    assert all('matrix' not in node and node.get('translation',[0]*3)==[0]*3 and
               node.get('rotation',[0,0,0,1])==[0,0,0,1] and
               node.get('scale',[1]*3)==[1]*3 for node in glb['nodes'])
    for m in glb['materials']:
        assert not any(m.get('emissiveFactor',[])) and 'emissiveTexture' not in m
        pbrdata=m['pbrMetallicRoughness']
        assert glb['textures'][pbrdata['baseColorTexture']['index']]['source']==0
        r,metal=MATERIALS[m['name']]
        assert abs(pbrdata['roughnessFactor']-r)<.001 and abs(pbrdata['metallicFactor']-metal)<.001
    exported={}
    for mesh in glb['meshes']:
        nt=0
        for prim in mesh['primitives']:
            attr=prim['attributes']
            assert prim.get('mode',4)==4 and 'TEXCOORD_0' in attr and 'TEXCOORD_1' not in attr
            assert 'COLOR_0' in attr
            nt+=glb['accessors'][prim['indices']]['count']//3
        exported[mesh['name']]=nt
    bpy.ops.import_scene.gltf(filepath=str(MODEL))
    bpy.context.view_layer.update()
    objs=bpy.data.objects
    assert len(objs)==9 and len(glb['nodes'])==9
    for o in objs:
        log('Node',o.name, o.type, 'parent',o.parent.name if o.parent else '(scene)')
    root=objs['OreDeposit']
    assert root.parent is None and root.type=='EMPTY'
    assert {x.name for x in root.children}==set(NAMES)
    mats=sorted(m.name for m in bpy.data.materials)
    log('Materials',mats)
    assert set(mats)==set(MATERIALS)
    images=[im for im in bpy.data.images if im.type=='IMAGE']
    assert len(images)==1 and images[0].size[:]==(W,W)
    log('JPEG dimensions',images[0].size[:])
    rows=[]
    total=0
    allcoords=[]
    for name in NAMES:
        par=objs[name]
        assert par.type=='EMPTY' and len(par.children)==1
        child=par.children[0]
        assert child.name==name+'_Mine' and child.type=='MESH'
        me=child.data
        assert len(me.uv_layers)==1
        me.calc_loop_triangles()
        num=len(me.loop_triangles)
        assert 4000<=num<=12000 and num==exported[child.name]
        total+=num
        # Convert imported Blender world coordinates back to glTF (+Y up).
        pts=[(p.x,p.z,-p.y) for p in (child.matrix_world@v.co for v in me.vertices)]
        allcoords.extend(pts)
        lo=[min(a) for a in zip(*pts)]
        hi=[max(a) for a in zip(*pts)]
        dim=[b-a for a,b in zip(lo,hi)]
        assert max(hi[0],hi[2],-lo[0],-lo[2])<=1.50001 and abs(lo[1])<.0001
        if name=='Full': assert .68<hi[1]<.92
        log(name,num,'triangles, glTF min',coords(lo),'max',coords(hi),'size',triple(dim))
        clearance=approach(me)
        log(name,'fraction of approach ring at or below 0.2 tiles',round(clearance,3))
        assert clearance>.7
        rows.append(f'| `{name}` | `{child.name}` | {num:,} | {triple(dim)} | {clearance:.1%} |')
    assert 16000<=total<=48000
    log('Total',total,'triangles')
    lo=[min(a) for a in zip(*allcoords)]
    hi=[max(a) for a in zip(*allcoords)]
    dimensions=triple([b-a for a,b in zip(lo,hi)])
    log('Overall glTF min',coords(lo),'max',coords(hi),dimensions)
    notes=f"""# Ore Deposit

Original desert ore workings for a tile-based RTS. Blender {bpy.app.version_string} built the model and a fresh Blender process re-imported it. All dimensions are in tiles.

## Integration

`OreDeposit` sits at the ground centre. Its four direct children are identity transforms. Each contains one self-contained mesh. Enable exactly one stage at runtime. All four are visible and coincident on export.

| Stage | Mesh | Triangles | glTF X × Y (up) × Z | Low approach area |
| --- | --- | ---: | --- | ---: |
{chr(10).join(rows)}
| **Total** | **4 meshes** | **{total:,}** | **{dimensions}** | — |

The GLB is **{size:,} bytes** ({size/1e6:.3f} MB). Its glTF bounds run from `{coords(lo)}` to `{coords(hi)}`. Triangle counts from the glTF index accessors match the fresh import. The service hoist is the highest point in OneThird and Empty. The last column shows the share of the 0.6–1.3 tile approach ring at or below 0.2 tiles, sampled from above on a 0.02 tile grid.

## Surface and construction

- `Rock` covers the benches, fines and broken stone. `Ore` covers dark metallic lumps. `Ground` covers the apron. `Salvage` covers the conveyor, hoist, three drums and boards.
- One shared 2048 × 2048 JPEG base-colour atlas was baked in UV space at quality 88. The embedded image uses bufferView {item['bufferView']} with no URI. There is one UV channel. Repeated rock, debris and equipment details reuse atlas areas. Retain COLOR_0 for the dust and contact shading.
- Roughness and metallic values are constant per material. There is no emission, external texture, camera, light or animation in the GLB.
- The pit floor sits 0.015 above the terrain. The surrounding spoil gives it depth. The drill holes have recessed walls. Soot, tyre treads and bucket grooves are baked surface details. No texture fallback was needed.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_ore_deposit.py` from this directory. The script exports, starts a fresh headless Blender process for verification and renders the imported model. The stage offsets, desert surface, sun and 2.1 × 0.95 × 0.85 truck reference box exist only in the 50° preview.
"""
    (HERE/'NOTES.md').write_text(notes,encoding='utf-8')

if __name__=='__main__':
    if '--' in sys.argv and 'check-import' in sys.argv:
        verify()
        preview()
    else:
        clean()
        parts=build()
        atlas=bake([p.imprints for p in parts])
        write_model(parts,atlas)
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','check-import'],check=True,cwd=HERE)
        log('Build and import verification complete')
