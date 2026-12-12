"""Notre-Dame de Paris. Run in Blender's factory startup, in the output directory.
All relief, including the atlas, is computed here. No source images are needed.
Blender space is east +Y, south +X, up +Z. The west facade looks along -Y.
"""
import bpy
from mathutils import Vector
import os, sys, math, struct, random, json, subprocess, tempfile, time
from pathlib import Path
from math import sin, cos, pi, tau, sqrt, atan2, hypot, floor

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
GLB = HERE / 'notre_dame.glb'
NOTES = HERE / 'NOTES.md'
CHECK = '--check' in sys.argv
T0 = time.time()
def log(*args):
    print('[%5.1fs]' % (time.time()-T0), *args, flush=True)

# A small software colour baker. Regions have gutters extending six texels.
# Repeated architecture deliberately instances UV regions. Large faces use
# metric projections, mouldings and tracery use their own local coordinates.
SIZE = 2048
rects = {
 'pave':(0,0,768,1152), 'stone':(768,0,512,512), 'rose':(1280,0,512,512),
 'burn':(1792,0,256,512), 'lead':(768,512,640,384), 'scorch':(1408,512,640,384),
 'ash':(768,896,384,256), 'gallery':(1152,896,448,256), 'rail':(1600,896,448,256),
 'old':(0,1152,512,512), 'shade':(512,1152,512,512), 'lancet':(1024,1152,256,512),
 'bell':(1280,1152,192,512), 'door':(1472,1152,320,512), 'blind':(1792,1152,256,512),
 'zinc':(0,1664,512,384), 'slate':(512,1664,384,384), 'trim':(896,1664,384,128),
 'corbel':(896,1792,384,128), 'beam':(896,1920,384,128), 'soot':(1280,1664,384,384),
 'iron':(1664,1664,192,384), 'spire':(1856,1664,192,384)
}
def sat(a):
    return 0 if a<0 else 1 if a>1 else a
def mix(a,b,f):
    return a + (b-a)*f
def col(c,k):
    return (c[0]*k,c[1]*k,c[2]*k)

nr = random.Random(1859)
lattice = [nr.random()-.5 for i in range(65536)]
def hsh(x,y):
    return lattice[(x*1531 + y*2447)&65535]
def noise(x,y):
    i,j=floor(x),floor(y)
    a=x-i
    b=y-j
    a*=a*(3-2*a)
    b*=b*(3-2*b)
    return mix(mix(hsh(i,j),hsh(i+1,j),a), mix(hsh(i,j+1),hsh(i+1,j+1),a), b)
def seam(x):
    return abs((x+.5)%1-.5)

# Field of dressed blocks with discoloured joints, fine vertical runoff,
# grime in the splash zone, little groups of chipped craters and soot.
def stone(u,v,tag):
    sx=1.55 if tag=='burn' else 3.1
    x,y=u*sx, v*3.1
    q=y*17.5
    j=int(q)
    p=x*7.2+.46*(j%2)+.46*hsh(j,34)
    i=floor(p)
    stain=noise(x*8, y*1.4)
    streak=noise(x*61+34,y*3)
    mineral=noise(x*35,y*39)
    k=.968+.10*hsh(i,j)+.09*mineral+.13*stain+.08*streak
    edge=min(seam(p)*2.4,seam(q))
    k-=.19*sat(1-edge*10)+.075*sat(1-edge*3.3)
    k-=.31*sat(1-y*.99+.26*stain)**2+.15*sat(1-y*5.1)
    k-=.09*sat(1-(3.1-y)*7)
    k-=.23*sat((stain+.33*streak-.08)*3)*(.5+.5*sat(1-y*.55))
    if tag=='shade':
        k*=.685
    if tag=='old':
        k*=.90-.2*sat(.45+stain)
    if tag=='burn':
        soot=sat((y-1.04)*.80 + .68*stain + streak*.45+mineral*.22+.14*cos(x*11))
        k*=1-.74*soot
    if tag in ('old','burn'):
        # Shot-spalled stone. Only dark and muted exposed surfaces.
        a,b=x*2.34,y*2.34
        aa,bb=int(a),int(b)
        if hsh(aa-2,bb+7)>.12:
            dx=a-aa-.5-.45*hsh(aa,bb)
            dy=b-bb-.5-.42*hsh(aa,bb+1)
            r=hypot(dx,dy)+.055*mineral
            k*=1-.42*sat(1.4-r*15)-.21*sat(1.14-r*4)-.16*sat(1-abs(r-.10)*30)
    return (213*k+2,202*k+3,177*k+9)

def paving(u,v):
    x,y=6*u,9*v
    dx,dy=min(x,6-x),min(y,9-y)
    bd=min(dx,dy)
    s=noise(x*1.3,y*1.3)
    n=noise(x*22,y*22)
    # Perimeter curb, two rain channels, and staggered setts.
    k=1+.15*s+.08*n
    if bd<.135:
        p=(x if dy<dx else y)*4
        q=bd/.135
        k*=1.18-.28*sat(1-bd*40)
    elif bd<.19 or abs(dx-.62)<.041 and dy>.33:
        p=(x if dy<dx else y)*8
        q=(bd-.135)/.055 if bd<.19 else (dx-.579)/.082
        k*=.71
    elif y<.689 and .66<x<5.34:
        p=(x-3)*4.1+.5*int((y-.19)*6)
        q=(y-.19)*6
        k*=1.075
    else:
        p=y*7.5+.50*(int(x*11.5)%2)+.22*hsh(int(x*11.5),-1)
        q=x*11.5
        if .79<dx<.92 or .305<dy<.412:
            k*=1.12
            p=y*5 if dx<.92 else x*5
            q=(dx-.79)/.13 if dx<.92 else (dy-.305)/.107
    a,b=seam(p)*1.45,seam(q)
    d=min(a,b)-.056*sat(1-(a+b)*4)+.028*n
    k*=1+.20*hsh(floor(p),floor(q))-.27*sat(1-d*9)-.12*sat(1-d*3.7)
    radius=hypot(x-3,max(0,y-7.15)) if y>.73 else hypot(max(0,abs(x-3)-1.43),y-.73)+1.35
    k*=1-.37*sat((1.95-radius+.25*s+.1*n)*2.9)
    k*=1-.33*sat(1-hypot(abs(x-3)-1.66,y-4)*1.38+.3*s)
    return (113*k,110*k,104*k)

def metal(u,v,tag):
    a,b={'lead':(16,3),'scorch':(16,3),'ash':(11,2),'zinc':(13,3),
         'slate':(10,11),'spire':(3,6),'iron':(5,5),'soot':(5,6)}[tag]
    q=v*b
    p=u*a+(.5*(int(q)%2) if tag=='slate' else 0)
    q+=.5*(int(p)%2) if tag!='slate' else 0
    pat=noise(u*55,v*3)
    n=noise(u*19,v*8)
    d=seam(p)
    k=1+.135*hsh(int(p),int(q))+.14*pat+.10*n+.08*noise(u*100,v*53)
    k-=.37*sat(1-d*16)+.13*sat(1-d*5)
    k+=.145*sat(1-abs(p%1-.087)*24)
    k-=.25*sat(1-seam(q)*(17 if tag=='slate' else 45))
    k*=1-.22*sat(1-min(v,1-v)*12)
    if tag=='ash':
        k*=1-.75*sat(.06+.77*v+.5*n+.41*pat-.34*cos(u*tau))
    if tag=='scorch':
        k*=1-.78*sat(1-3.2*u+.49*n+.4*pat+.19*v)
    if tag=='spire':
        k*=1-.55*sat(.9-2*v+.26*n)
    return col({'zinc':(119,127,132),'slate':(79,85,90),'soot':(45,43,41),
               'iron':(46,50,48),'spire':(98,106,112)}.get(tag,(97,103,110)),k)

def mould(d,w):
    # Weathered, fluted limestone, darker on either side.
    t=abs(d)/w
    return 0 if t>1.22 else sat((1.22-t)*4)*(.68+.25*sat(1-t*1.8)+.17*sat(1-abs(t-.65)*7))
def tracery(c,g,f):
    return (mix(g[0],c[0],f),mix(g[1],c[1],f),mix(g[2],c[2],f))
def wheel(x,y):
    r=hypot(x,y)
    a=atan2(y,x)/tau
    f=max(mould(r-.973,.033),mould(r-.596,.019),mould(r-.175,.022))
    # Twelve inner petals and twenty-four outer lancets with foiled crowns.
    for count,r0,r1,t,w in ((12,.17,.425,.118,.018),(24,.59,.804,.098,.0145)):
        if r0-.025 < r < r1+t+.075:
            ang=(seam(a*count))*tau/count
            h=r*cos(ang)-r1
            s=r*sin(ang)
            f=max(f,mould(hypot(s,max(0,h))-t,w))
            if h>-.066:
                f=max(f,mould(hypot(s,h)-t*.69,w*.62),
                      mould(hypot(s-.040,h+.023)-.035,w*.44))
            if h<-.03:
                f=max(f,mould(s,w*.43))
    if r<.18:
        ang=seam(a*8)*tau/8
        f=max(f,mould(hypot(r*cos(ang)-.106,r*sin(ang))-.040,.013),mould(r-.055,.014))
    if r>.897 or .53<r<.6:
        n=24 if r>.897 else 12
        ang=(.5-seam(a*n))*tau/n
        f=max(f,mould(hypot(r*cos(ang)-(.92 if n==24 else .54),r*sin(ang))-.035,.011))
    g=(37,40,44) if seam(20*r)>.04 and seam(a*48)>.035 else (20,23,25)
    return tracery((188,176,151),g,f)

def archdist(x,y,r,base,rise):
    return hypot(abs(x)+.50*r,max(0,y-base)*1.41421356*r/rise)-1.5*r
def opening(u,v,tag):
    x=u*2-1
    k=1+.085*noise(u*22,v*12)+.065*noise(u*81,v*55)
    if tag=='bell':
        p=v*26
        b=(p%.999)
        k*=.48+.77*b**.6+.22*sat(1-abs(b-.84)*12)
        if abs(x)>.84: k*=.55
        if abs(x)<.045: k*=.65
        return col((66,65,60),k)
    if tag=='door':
        if v<.56:
            p=(x+1)*8
            k*=1-.30*sat(1-seam(p)*10)-.24*abs(x)**4-.29*sat(1-v*6)
            if min(seam(v*6+.19)*2,abs(abs(x)-.88),abs(abs(x)-.12))<.03:
                k*=.45
            if min(abs(v-.16),abs(v-.42)) < .014 and abs(x)>.31: k*=.52
            return col((71,60,50),k)
        y=(v-.56)/.44
        f=max(mould(seam(y*4),.11),mould(archdist((x*6)%2-1,(y*4)%1,.78,.36,.54),.18))
        return col((92,84,72),k*(.84+f*.64)*(1-.35*y))
    y=v*4
    f=mould(archdist(x,y,.93,2.58,1.35),.074)
    f=max(f,mould(archdist(abs(x)-.42,y,.387,2.24,.60),.055) if y<2.9 else 0)
    if y>2.50:
        r=hypot(x,y-3.13)
        f=max(f,mould(r-.39,.061),mould(r-.31,.029))
        if r<.32:
            a=atan2(y-3.13,x)
            f=max(f,mould(hypot(.16-abs(r*cos(a)),r*sin(a))-.126,.032),
                  mould(hypot(.16-abs(r*sin(a)),r*cos(a))-.126,.032))
    glass=(42,45,47) if tag=='lancet' else (100,92,79)
    if seam((x+y)*3.8)<.05 or seam((x-y)*3.8)<.05 or seam(y*1.62)<.032:
        glass=col(glass,.56)
    return col(tracery((173,162,140),glass,f),k*(.78+.22*sat(v*6)))
def strip(u,v,tag):
    k=1+.10*noise(u*20,v*3)+.07*noise(u*92,v*20)
    if tag=='beam':
        return col((55,47,41),k*(.91+.49*noise(u*4,v*65)+.22*noise(u*15,v*20)-.34*abs(v*2-1)**4))
    if tag=='trim':
        k*=1-.2*sat(1-seam(8*u)*22)-.28*(1-v)**4-.12*sat(1-abs(v-.68)*25)
        return col((205,194,171),k)
    if tag=='gallery':
        x=seam(u*5)*2
        y=v*3.1
        f=max(mould(archdist(x,y,.88,1.82,1.0),.13),mould(archdist(x,y,.63,1.82,.8),.09))
        f=max(f,mould(y-.235,.094),mould(y-2.88,.114),mould(y-1.79,.063))
        g=109+34*noise(44*u,v*6)-20*(1-v)
        if .42<y<1.69 and x<.42:
            g+=30-25*seam(20*u)
        return col(tracery((212,201,178),(g,g*.932,g*.80),f),k)
    if tag=='rail':
        x=seam(u*6)*2
        y=(v-.5)*2
        f=max(mould(hypot(x,y)-.81,.14),mould(abs(y)-.90,.12))
        if hypot(x,y)<.8:
            f=max(f,mould(hypot(x-.37,y)-.29,.08),mould(hypot(x,abs(y)-.37)-.29,.08))
        return col(tracery((204,191,169),(71,68,61),f),k)
    x=seam(u*10)
    k*=.56 if x>.28 and v<.78 else 1
    return col((191,181,159),k*(.66+.34*v))

def bake(folder):
    log('Baking 2048 square colour atlas')
    out=bytearray([96,100,103,255])*(SIZE*SIZE)
    dust=random.Random(1163)
    for tag,(x0,y0,w,h) in rects.items():
        log('Baking',tag)
        if tag=='pave': fn=paving
        elif tag=='rose': fn=lambda u,v: wheel(2*u-1,2*v-1)
        elif tag in ('stone','shade','old','burn'): fn=lambda u,v: stone(u,v,tag)
        elif tag in ('bell','door','lancet','blind'): fn=lambda u,v: opening(u,v,tag)
        elif tag in ('lead','ash','scorch','slate','zinc','spire','iron','soot'): fn=lambda u,v: metal(u,v,tag)
        else: fn=lambda u,v: strip(u,v,tag)
        for j in range(h):
            v=sat((j-6+.5)/(h-12))
            at=((y0+j)*SIZE+x0)*4
            for i in range(w):
                u=sat((i-6+.5)/(w-12))
                r,g,b=fn(u,v)
                grain=dust.random()*7-4
                out[at]=int(min(255,max(0,b+grain)))
                out[at+1]=int(min(255,max(0,g+grain)))
                out[at+2]=int(min(255,max(0,r+grain)))
                at+=4
    raw=folder/'Paris.tga'
    raw.write_bytes(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,SIZE,SIZE,32,8)+out)
    src=bpy.data.images.load(str(raw))
    # Force Blender's lazy image loader to read the TGA before we change
    # filepath_raw, otherwise an unloaded image would point at an empty file.
    log('Atlas raster',tuple(src.size),src.pixels[0])
    assert src.has_data
    src.file_format='JPEG'
    src.filepath_raw=str(folder/'Lutetia.jpg')
    src.save(quality=88)
    bpy.data.images.remove(src)
    img=bpy.data.images.load(str(folder/'Lutetia.jpg'))
    img.name='Notre-Dame | limestone, lead and ash'
    img.pack()
    log('Baked and packed JPEG')
    return img

# Geometry is assembled as oriented planar polygons with per-corner UVs.
V=Vector
Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
parts={name:[] for name in ('Base','Cathedral','Cathedral.FlyingButtresses','Roof','Spire')}
def group(name):
    global active
    active=name
def tally():
    return {k:sum(len(p[0])-2 for p in faces) for k,faces in parts.items()}
def progress(section):
    ts=tally()
    log(section,sum(ts.values()),ts)
def point(x,y,z=0):
    return V((x,y,z))
def uvmap(tag,vs,n):
    heights=[p.z for p in vs]
    if abs(n.z)>.999:
        a=[p.x for p in vs]
        b=[p.y for p in vs]
    else:
        tangent=Z.cross(n).normalized()
        a=[p.dot(tangent) for p in vs]
        b=[p.dot(n.cross(tangent)) for p in vs]
    lo,hi=min(a),max(a)
    base,top=min(b),max(b)
    w,h=max(hi-lo,1e-6),max(top-base,1e-6)
    if tag in ('stone','old','shade','burn'):
        dx=1.55 if tag=='burn' else 3.1
        ru=min(w/dx,1)
        rv=min(h/3.10,1)
        u0=(.50+hsh(int(lo*19),int(hi*34)))*(1-ru)
        v0=max(0,min(1-rv,min(heights)/3.1))
        if min(heights)>2.6: v0=min(.43+(min(heights)-2.60)/3.1,1-rv)
        return [(u0+ru*(i-lo)/w,v0+rv*(j-base)/h) for i,j in zip(a,b)]
    if tag in ('trim','rail','corbel','gallery'):
        ru=min(1,max(.08,w/(.81 if tag!='trim' else 1.37)))
        if tag=='rail': ru=round(ru*6)/6 if ru>.16 else ru
        u0=0 if tag!='trim' else .23*(1-ru)
        return [(u0+(i-lo)/w*ru,(j-base)/h) for i,j in zip(a,b)]
    return [((i-lo)/w,(j-base)/h) for i,j in zip(a,b)]

def face(vs,tag='stone',normal=None,uv=None):
    vs=list(vs)
    n=(vs[1]-vs[0]).cross(vs[2]-vs[0])
    if n.length<1.e-9:
        raise ValueError(('Zero area',active,tag,vs))
    if normal is not None and n.dot(normal)<0:
        vs.reverse()
        if uv is not None: uv=list(reversed(uv))
        n=-n
    n.normalize()
    if uv is None: uv=uvmap(tag,vs,n)
    x,y,w,h=rects[tag]
    coords=[((x+6+sat(s)*(w-12))/SIZE,(y+6+sat(t)*(h-12))/SIZE) for s,t in uv]
    parts[active].append((vs,coords,tag))
UNIT=[(0,0),(1,0),(1,1),(0,1)]
class Facade:
    def __init__(self,o,n):
        self.o=o
        self.n=n.normalized()
        self.r=Z.cross(self.n)
    def p(self,u,d,z):
        return self.o+self.r*u+self.n*d+Z*z
    def move(self,u=0,d=0):
        return Facade(self.p(u,d,0),self.n)
    def panel(self,u,d,w,b,t,tag,count=1):
        a=u-w/2
        for j in range(count):
            u0=a+w*j/count
            u1=a+w*(j+1)/count
            face([self.p(u0,d,b),self.p(u1,d,b),self.p(u1,d,t),self.p(u0,d,t)],tag,self.n,UNIT)
    def block(self,u,d,w,l,b,t,tag='stone',caps=1,up=None):
        # Three optional bits of the box can be dropped for built-in masonry.
        a,bk=u-w/2,d-l/2
        right,fr=u+w/2,d+l/2
        pts=[self.p(a,fr,b),self.p(right,fr,b),self.p(right,bk,b),self.p(a,bk,b)]
        if up is None: above=[p+Z*(t-b) for p in pts]
        else:
            W,L,du,dd=up
            above=[self.p(u+du+i*W/2,d+dd+j*L/2,t) for i,j in ((-1,1),(1,1),(1,-1),(-1,-1))]
        for i in range(4):
            j=(i+1)%4
            face([pts[i],pts[j],above[j],above[i]],tag)
        if caps&1: face(above,tag,Z)
        if caps&2: face(pts,tag,-Z)
    def beam(self,u,d,z,U,D,H,w,l,tag='trim',ends=False):
        bar(self.p(u,d,z),self.p(U,D,H),w,l,tag,self.n,ends)

F=Facade(point(0,0),-Y)
def block(x,y,w,l,b,t,tag='stone',caps=1,up=None):
    F.block(x,-y,w,l,b,t,tag,caps,up)
def bar(p,q,w,l,tag='trim',axis=Z,ends=False):
    along=(q-p).normalized()
    if abs(along.dot(axis))>.999: axis=Y
    a=along.cross(axis).normalized()*w*.5
    b=along.cross(a).normalized()*l*.5
    ring=[-a-b,a-b,a+b,-a+b]
    for i,r in enumerate(ring):
        s=ring[(i+1)%4]
        face([p+r,p+s,q+s,q+r],tag,r+s,UNIT if tag=='beam' else None)
    if ends:
        face([p+r for r in ring],tag,-along)
        face([q+r for r in ring],tag,along)

def spindle(c,b,t,r,R,tag='stone',sides=8,angle=pi/8,cap=False):
    dirs=[point(cos(angle+tau*i/sides),sin(angle+tau*i/sides)) for i in range(sides)]
    a=[c+n*r+Z*b for n in dirs]
    e=[c+n*R+Z*t for n in dirs]
    for i,n in enumerate(dirs):
        j=(i+1)%sides
        if R>0:
            face([a[i],a[j],e[j],e[i]],tag)
        else:
            face([a[i],a[j],e[i]],tag,n,[(0,0),(1,0),(.5,1)] if tag in ('spire','iron','slate') else None)
    if cap and R: face(e,tag,Z)
def band(f,d,w,b,t,tag='trim',l=.07):
    f.block(0,d-l/2,w,l,b,t,tag,3)

# Two-centred Gothic arch, from left jamb across the crown to right jamb.
def arch(r,b,h,rise,steps):
    chain=[(-r,b)]
    for i in range(steps+1):
        a=i*math.acos(1/3)/steps
        chain.append((r*(.5-1.5*cos(a)),h+rise*sin(a)/sqrt(8/9)))
    return chain+[(-x,z) for x,z in chain[:-1][::-1]]
def opening_geo(f,r,b,h,rise,tag,profile,steps=4,d0=.004):
    pts=arch(r,b,h,rise,steps)
    d=d0
    inner=[f.p(x,d,z) for x,z in pts]
    if tag:
        face(inner,tag,f.n,[(.5+x/(2*r),(z-b)/(h+rise-b)) for x,z in pts])
    for expand,offset,mat in profile:
        pts=arch(r+expand,b,h,rise+expand*1.10,steps)
        outer=[f.p(x,d0+offset,z) for x,z in pts]
        for i in range(len(pts)-1):
            # Profile follows the arch from inside out. Jamb returns face in.
            face([inner[i],inner[i+1],outer[i+1],outer[i]],mat)
        inner=outer
        d=d0+offset

def rose(f,z,r,segments=32):
    ring=[(cos(i*tau/segments),sin(i*tau/segments)) for i in range(segments)]
    rim=None
    for scale,d,mat in ((1,.009,'rose'),(1.034,.049,'shade'),(1.098,.064,'trim'),
                        (1.129,.036,'old'),(1.198,.070,'stone'),(1.20,.0,'old')):
        loop=[f.p(r*scale*x,d,z+r*scale*y) for x,y in ring]
        if rim is None:
            face(loop,mat,f.n,[(.5+x*.5,.5+y*.5) for x,y in ring])
        else:
            for j in range(segments):
                k=(j+1)%segments
                face([rim[j],loop[j],loop[k],rim[k]],mat)
        rim=loop

def doorway(f,b,size):
    # Deep archivolts and carved, splayed jambs.
    r=.269*size
    h=b+.414*size
    prof=[(.010,.059,'shade'),(.042,.068,'old'),(.060,.111,'shade'),
          (.096,.124,'stone'),(.119,.164,'old'),(.151,.175,'trim'),
          (.177,.21,'old'),(.21,.22,'stone'),(.22,.0,'shade')]
    opening_geo(f,r,b,h,.316*size,'door',[(w*size,d*size,m) for w,d,m in prof],6)
    f.block(0,.049,.036*size,.09,b,h,'old')
    f.block(0,.052,.557*size,.083,h-.021,h+.017,'trim',3)
    for s in (-1,1):
        f.block(.387*s*size,.108,.205*size,.216,b,b+.124*size,'old')
        f.block(.38*s*size,.109,.222*size,.23,h-.021,h+.019,'trim',3)
        for i in range(2):
            spindle(f.p(s*(.32+.081*i)*size,(.092+.058*i)*size,0),b+.105*size,h-.012,
                    .023*size,.023*size,'stone',5)

C=.86                        # crossing centre
A=2.685                      # centre of chevet
W=-3.655                     # west face of the main screen
RW=.655                      # half span of the high roof
RH=3.30
E=2.385
TY=.706
S=1.637
def foundation():
    group('Base')
    block(0,0,6,9,0,.031,'pave',3)
    for i in range(3):
        block(0,-3.78,3.602-.078*i,.66-.132*i,.031+.022*i,.053+.022*i,'old')
        for side in (-1,1):
            block(side*1.865,C,.62-.131*i,1.55-i*.1,.031+.022*i,.053+.022*i,'old')
    # Uneven fallen ashlar and a few fragmented mouldings on the pavement.
    rng=random.Random(74)
    patches=[(1.93,-.78,19),(-1.86,-.19,12),(1.93,-2.50,7),
             (-1.77,1.96,7),(-1.46,3.69,8),(.91,4.08,6),(1.44,-4.19,6)]
    for x,y,count in patches:
        for j in range(count):
            scale=rng.uniform(.044,.100) if j<4 else rng.uniform(.018,.053)
            dx=rng.uniform(-.39,.40)
            dy=rng.uniform(-.46,.45)
            p=point(x+dx*(.24 if j<3 else 1),y+dy*(.24 if j<3 else .83))
            if abs(p.y)>4.39 or (p.y<-3.77 and abs(p.x)<1.85 and p.y>-4.15): continue
            theta=rng.random()*pi
            dirs=[point(cos(theta+i*tau/4),sin(theta+i*tau/4)) for i in range(4)]
            foot=[p+n*scale*rng.uniform(.7,1.42)+Z*.031 for n in dirs]
            top=[v+n*scale*rng.uniform(-.55,.25)+Z*scale*rng.uniform(.35,1.28) for v,n in zip(foot,dirs)]
            mat=rng.choice(('shade','old','stone','stone'))
            face(top,mat,Z)
            for i in range(4):
                k=(i+1)%4
                face([foot[i],foot[k],top[k],top[i]],mat)
    for x,y,a in ((2.12,-.85,-.6),(-1.92,-.39,.77)):
        f=Facade(point(x,y),point(cos(a),sin(a)))
        f.block(0,0,.132,.248,.031,.142,'old',1,(.116,.17,.016,.034))
        f.block(0,-.102,.153,.043,.032,.155,'trim')
        bar(f.p(.014,.144,.083),f.p(.031,.299,.064),.072,.075,'old',Z,True)

def west():
    group('Cathedral')
    f=Facade(point(0,W),-Y)
    block(0,W+.604,3.188,1.208,.086,2.346,'stone')
    # Returns of the front towards the side aisles
    for s in (-1,1):
        side=Facade(point(1.594*s,W+.604),X*s)
        for j in (-1,1):
            opening_geo(side.move(j*.238),.162,.30,.728,.225,'lancet',[(.026,.04,'old')])
            opening_geo(side.move(j*.238),.16,1.42,1.965,.227,'lancet',[(.036,.058,'trim')])
        for j in (-1,0,1):
            side.block(j*.526,.042,.127,.147,.09,2.375,'old' if j==0 else 'stone')
            side.block(j*.526,.053,.156,.172,.09,.39,'old')
        for b,t,mat in ((1.057,1.12,'trim'),(1.12,1.312,'gallery'),(1.312,1.36,'trim'),
                        (2.287,2.37,'trim')):
            side.block(0,.058,1.25,.15,b,t,mat, {1.057:2,1.12:0,1.312:1}.get(b,3))
        # East return at the back of the belfry
        rear=Facade(point(s*1.104,W+1.208),Y)
        opening_geo(rear,.24,1.37,1.925,.31,'blind',[(.048,.061,'stone')])
        band(rear,.071,1.055,2.306,2.375)
    for j in (-1,0,1):
        doorway(f.move(j*1.055),.097,1.02 if not j else .908)
    band(f,.221,3.292,1.042,1.102,'trim',.235)
    f.block(0,.074,3.2,.158,1.102,1.32,'old',0)
    f.move(d=.154).panel(0,.003,3.185,1.102,1.32,'gallery',6)
    band(f,.214,3.30,1.32,1.383,'trim',.224)
    rose(f,1.858,.393)
    for j in (-1,1):
        bay=f.move(j*1.06)
        for k in (-1,1):
            opening_geo(bay.move(.188*k),.144,1.397,1.894,.191,'lancet',
                        [(.005,.05,'shade'),(.04,.081,'trim'),(.048,0,'old')],4)
        opening_geo(bay,.397,1.397,1.95,.327,None,[(.025,.068,'old'),(.055,.091,'trim')],5)
        rose(bay,2.148,.095,12)
    # The four deep structural strips give the characteristic tripartite screen.
    for i in (-3,-1,1,3):
        u=i*.526
        f.block(u,.106,.123,.295,.097,1.063,'old',1,(.101,.254,0,-.013))
        f.block(u,.130,.165,.31,.097,.336,'shade',1,(.15,.28,0,0))
        f.block(u,.127,.135,.245,1.38,2.33,'stone')
        f.block(u,.212,.065,.116,1.38,2.31,'trim')
        f.block(u,.118,.181,.314,2.25,2.315,'trim',3)
        f.block(u,.133,.167,.245,.952,1.023,'trim',3)
    band(f,.216,3.318,2.325,2.392,'trim',.254)
    # Freestanding arcaded crown. The centre bay is open to the sky.
    block(0,W+.468,3.225,1.013,2.353,2.39,'old')
    block(0,W+.56,1.025,.99,2.39,2.398,'slate')
    for i in range(16):
        u=(i-7.5)*.206
        f.block(u,.139,.048,.114,2.38,2.697,'stone',0)
        f.block(u,.142,.076,.135,2.555,2.595,'trim',3)
        if i==15: continue
        cell=f.move(u+.103,.184)
        opening_geo(cell,.080,2.567,2.582,.102,None,[(.022,.009,'stone')],3)
        pts=arch(.08,2.565,2.582,.102,3)[1:-1]
        for j in range(len(pts)-1):
            a,b=pts[j:j+2]
            face([cell.p(a[0],.005,a[1]),cell.p(b[0],.005,b[1]),
                  cell.p(b[0],-.093,b[1]),cell.p(a[0],-.093,a[1])],'old',-Z)
    band(f,.218,3.317,2.677,2.723,'trim',.23)
    band(f,.175,3.267,2.723,2.80,'rail',.141)
    f.panel(0,.18,3.21,2.719,2.797,'rail',5)
    band(f,.191,3.292,2.80,2.823,'trim',.176)
    # Gable behind the balustrade
    q=Facade(point(0,W+.89),-Y)
    face([q.p(-.66,0,2.37),q.p(.66,0,2.37),q.p(0,0,3.329)],'old',-Y)
    for i in (-1,1):
        q.beam(0,.012,3.334,i*.652,.012,2.37,.049,.079)
    opening_geo(q,.141,2.764,2.884,.175,'bell',[(.035,.053,'trim')])
    for s in (-1,1): belfry(s)
    progress('Westwork')

def belfry(s):
    ctr=point(s*1.072,W+.55)
    x,y=ctr.x,ctr.y
    block(x,y,1.003,1.043,2.378,3.915,'stone')
    block(x,y,1.078,1.119,2.665,2.755,'old',3)
    block(x,y,1.108,1.147,2.760,2.805,'trim',3)
    for n in (X,-X,Y,-Y):
        w=1.043 if n.x else 1.003
        f=Facade(ctr+n*(.5015 if n.x else .5215),n)
        if n.y>-.9:
            f.panel(0,.008,w,2.39,2.666,'gallery',2)
        for side in (-1,1):
            g=f.move(side*.1855)
            opening_geo(g,.134,2.821,3.478,.261,'bell',
                        [(.008,.051,'shade'),(.032,.067,'stone'),(.045,.026,'old'),(.054,.002,'stone')],5)
        f.block(0,.041,.051,.103,2.797,3.509,'trim')
        for j in (-1,1):
            f.block(j*.384,.044,.052,.108,2.796,3.52,'stone')
        f.panel(0,.002,.77,3.769,3.847,'corbel')
    for i in (-1,1):
        for j in (-1,1):
            px,py=x+i*.469,y+j*.488
            block(px,py,.161,.165,2.773,3.864,'stone',0,(.142,.151,0,0))
            block(px,py,.183,.181,2.788,2.905,'trim')
            block(px,py,.169,.176,3.678,3.757,'trim',3)
            block(px,py,.136,.142,3.897,4.012,'stone')
            # Clustered jamb shafts, stepped into the base of the parapet
            spindle(point(px+.055*i,py+.056*j),2.867,3.712,.049,.044,'trim',6)
            block(px,py,.207,.213,3.755,3.833,'trim',3,(.17,.17,0,0))
    block(x,y,1.117,1.159,3.827,3.885,'trim',3)
    block(x,y,1.063,1.103,3.885,3.922,'old',3)
    for n in (X,-X,Y,-Y):
        w=1.066 if n.x else 1.026
        f=Facade(ctr+n*(.49 if n.x else .51),n)
        f.block(0,0,w,.065,3.90,3.98,'rail')
        f.block(0,0,w+.019,.08,3.98,4.00,'trim')
        for j in (-1,0,1):
            f.block(j*.23,0,.047,.096,3.907,4.008,'stone')
    group('Roof')
    block(x,y,.933,.969,3.922,3.925,'slate')
    block(x,y,.502,.612,3.924,3.951,'iron')
    # Shallow hipped weather cover below the level of the flat stone rim
    for i in (-1,1):
        face([point(x+i*.267,y-.318,3.952),point(x+i*.267,y+.318,3.952),
              point(x,y+.142,3.991),point(x,y-.142,3.991)],'lead',Z,[(0,0),(.55,0),(.415,.49),(.135,.49)])
        face([point(x-.267,y+i*.318,3.952),point(x+.267,y+i*.318,3.952),point(x,y+i*.142,3.991)],
              'lead',Z,[(0,0),(.48,0),(.24,.44)])
    block(x,y,.031,.309,3.983,3.997,'iron')
    group('Cathedral')

def flyer(f,idx,smoke=False,broken=False,chip=False):
    group('Cathedral.FlyingButtresses')
    stone='burn' if smoke else ('old' if idx%5==2 else 'stone')
    cap='shade' if smoke else 'trim'
    f.block(0,1.465,.222,.501,.031,.238,'old',1,(.198,.464,0,0))
    f.block(0,1.472,.181,.44,.238,.892,stone,1,(.154,.317,0,.043))
    f.block(0,1.494,.211,.403,.286,.338,'old',3)
    f.block(0,1.526,.18,.34,.875,.96,cap,3,(.165,.291,0,.023))
    if chip:
        f.block(0,1.554,.151,.268,.96,1.10,stone,1,(.115,.184,-.015,-.041))
        f.block(-.022,1.507,.10,.163,1.1,1.33,'old',1,(.134,.245,.017,.029))
        f.block(0,1.544,.145,.24,1.33,1.58,stone)
    else:
        f.block(0,1.55,.155,.276,.958,1.58,stone,0,(.134,.202,0,-.013))
    f.block(0,1.54,.163,.239,1.52,1.586,cap,3,(.149,.216,0,0))
    f.block(0,1.546,.135,.179,1.586,1.735 if not broken else 1.638,stone,
            1 if broken else 0,(.116,.128,0,-.007) if not broken else (.067,.119,.022,.01))
    if not broken:
        f.block(0,1.54,.152,.16,1.706,1.748,cap,3)
        spindle(f.p(0,1.54,0),1.748,2.014 if idx%3 else 2.065,.102,0,stone,4,pi*.25)
    else:
        spindle(f.p(.015,1.562,0),1.636,1.70,.049,0,'shade',4)
    f.block(0,.623,.109,.119,1.345,2.341,stone,1,(.087,.108,0,0))
    # Exposed intrados of the flying arch follows a quadrant to the springing.
    # The separate coping slopes away from the wall like a shallow stone gutter.
    steps=7
    path=[]
    for i in range(steps+1):
        a=pi*.5*i/steps
        d=.601+.875*sin(a)
        z=1.13+.931*cos(a)**.93
        z1=2.280-.806*(d-.601)
        path.append([f.p(u,d,h) for u,h in ((-.049,z),(.049,z),(.049,z1),(-.049,z1))])
    for i in range(steps):
        for j in range(4):
            k=(j+1)%4
            if j==2: continue
            face([path[i][k],path[i+1][k],path[i+1][j],path[i][j]],'shade' if j==0 else stone)
    bar(f.p(0,.584,2.294),f.p(0,1.514,1.545),.126,.048,cap)
    f.block(0,.647,.143,.135,2.219,2.281,cap,3)
    if not broken:
        f.block(0,1.54,.047,.048,1.952,2.032 if idx%3 else 2.079,cap,1,(.029,.031,0,0))
    group('Cathedral')

def bay(f,lower,upper,smoke=False):
    # The panel planes are tangent to the polygon of the hemicycle.
    w=lower[0]
    d=lower[1]
    for span,depth,b,t,rise in ((w,d,.288,.746,.217),(upper[0],upper[1],1.514,1.995,.244)):
        r=min(.151,span*.351)
        g=f.move(d=depth)
        opening_geo(g,r,b,t,rise,'lancet',
                [(.009,.026,'shade'),(.025,.035,'old' if smoke else 'stone')],3)
        g.block(0,.019,r*2+.072,.058,b-.035,b+.005,'shade' if smoke else 'trim',3)
    if w>.47:
        for s in (-1,1):
            opening_geo(f.move(s*w*.37,d),.043,.291,.788,.114,'blind',[(.013,.029,'trim')],2)

def nave():
    group('Cathedral')
    start=W+1.197
    ext=1.279
    hi=.616
    # The high wall top closes the charred void just below the exposed rafters.
    block(0,(A+start)*.5,1.222,A-start,1.03,2.328,'shade')
    for side in (-1,1):
        for row,(a,b,num) in enumerate(((start,C-TY,6),(C+TY,A,3))):
            dy=(b-a)/num
            for i in range(num):
                y=a+(i+.5)*dy
                f=Facade(point(0,y),X*side)
                smoke=-1.09<y<.14
                for depth,z0,z1 in ((ext,.031,1.046),(hi,1.028,2.354)):
                    face(
                        [f.p(-dy/2,depth,z0),f.p(dy/2,depth,z0),f.p(dy/2,depth,z1),f.p(-dy/2,depth,z1)],
                        'burn' if smoke else ('old' if i%4==1 and z0<1 else 'stone'),f.n)
                bay(f,(dy,ext),(dy,hi),smoke)
            mid=Facade(point(0,(a+b)/2),side*X)
            for d,z,t,tag in ((ext,.041,.18,'old'),(ext,1.001,1.061,'corbel'),
                              (ext+.014,1.061,1.108,'trim'),(hi,1.442,1.48,'trim'),
                              (hi,2.282,2.341,'corbel'),(hi+.013,2.34,2.387,'trim')):
                mid.block(0,d,(b-a)+.005,.08,z,t,tag,3)
            for i in range(num+1):
                y=a+dy*i
                if not i: y+=.075
                if i==num and not row: y-=.083
                broken=(side,row,i) in ((1,0,4),(-1,0,5),(1,1,2))
                flyer(Facade(point(0,y),X*side),i,-1.04<y<.153,broken,side==1 and not row and i==4)
            group('Roof')
            # Slates fall to the outer gutter. The western last three bays are stained.
            for p,q,burn in ([(a,a+3*dy,False),(a+3*dy,b,True)] if not row else [(a,b,False)]):
                face([point(side*x,y,h) for x,y,h in ((1.346,p,1.101),(1.346,q,1.101),
                    (.598,q,1.45),(.598,p,1.45))],'ash' if burn else 'zinc',Z,UNIT)
            mid.block(0,1.34,b-a,.04,1.08,1.123,'iron')
            group('Cathedral')
    # Polygonal radiating chapels and their stepped roof.
    o=point(0,A)
    count=8
    da=pi/count
    k=cos(da/2)
    for i in range(count):
        a=i*da
        n=point(cos(a),sin(a))
        m=point(cos(a+da),sin(a+da))
        f=Facade(o,(n+m).normalized())
        for radius,b,t,mat in ((ext,.031,1.099,'stone'),(hi,1.28,2.383,'stone'),
                            (1.328,.032,.177,'old'),(1.33,1.03,1.103,'corbel'),
                            (.652,2.286,2.37,'corbel'),(.664,2.345,2.392,'trim')):
            face([o+d*radius+Z*z for d,z in ((n,b),(m,b),(m,t),(n,t))],mat,f.n)
            if radius not in (ext,hi):
                inner=ext-.021 if radius>1 else hi-.031
                face([o+d*r+Z*t for d,r in ((n,inner),(n,radius),(m,radius),(m,inner))],'trim',Z)
        bay(f,(ext*2*sin(da/2),ext*k),(hi*2*sin(da/2),hi*k))
        if i: flyer(Facade(o,n),i,False,i==3)
        group('Roof')
        face([o+d*r+Z*z for d,r,z in ((n,1.35,1.10),(m,1.35,1.10),(m,.591,1.457),(n,.591,1.457))],
             'zinc',Z,[(0,0),(.31,0),(.235,1),(.075,1)])
        face([o+n*RW+Z*E,o+m*RW+Z*E,o+Z*RH],'lead',Z,[(0,0),(.189,0),(.0945,1)])
        bar(o+n*RW+Z*E,o+Z*RH,.024,.022,'iron')
        group('Cathedral')
    progress('Nave, ambulatory and chevet')

def transept():
    group('Cathedral')
    for side in (-1,1):
        f=Facade(point(1.795*side,C),X*side)
        f.block(0,-.636,2*TY,1.272,.077,2.39,'stone')
        band(f,.064,1.403,.928,.985,'trim',.11)
        doorway(f,.097,.907)
        for i in (-1,1):
            opening_geo(f.move(i*.524),.067,.24,.647,.17,'blind',[(.028,.042,'trim')],3)
        band(f,.037,1.438,.982,1.167,'gallery',.083)
        f.panel(0,.039,1.405,.997,1.16,'gallery',2)
        band(f,.091,1.453,1.147,1.193,'trim',.111)
        rose(f,1.771,.487)
        band(f,.099,1.451,2.35,2.398,'trim',.138)
        for i in (-1,1):
            for j in range(2):
                g=Facade(point(side*(.916+.493*j),C+TY*i),Y*i)
                opening_geo(g,.161,1.462,1.973,.252,'lancet',
                    [(.007,.037,'shade'),(.04,.052,'trim')],3)
                if j==1: opening_geo(g,.116,.268,.733,.198,'blind',[(.022,.031,'old')],3)
            g=Facade(point(side*1.195,C+TY*i),Y*i)
            band(g,.036,1.211,2.283,2.351,'corbel')
            band(g,.053,1.216,2.351,2.386)
            g.block(0,.044,.135,.148,1.102,2.34,'stone')
            # Square pier with octagonal stair turret and pitched lead cap.
            u=i*.668
            f.block(u,.036,.159,.321,.095,1.15,'old',1,(.145,.238,0,-.028))
            f.block(u,.021,.179,.279,1.119,1.214,'trim',3)
            f.block(u,.009,.147,.211,1.214,2.43,'stone')
            f.block(u,.089,.078,.09,1.207,2.344,'trim')
            p=f.p(u,.005,0)
            spindle(p,2.384,2.468,.146,.138,'trim')
            spindle(p,2.468,2.747,.113,.104,'gallery')
            spindle(p,2.744,2.791,.123,.121,'trim')
            group('Roof')
            spindle(p,2.791,3.13,.13,0,'slate')
            group('Cathedral')
        # Gabled elevation, raking stone copings and three recessed lights.
        for d,n in ((0,f.n),(-.10,-f.n)):
            face([f.p(-.695,d,2.384),f.p(.695,d,2.384),f.p(0,d,3.412)],'stone',n)
        for j in (-1,1):
            f.beam(j*.712,-.039,2.378,0,-.039,3.445,.058,.158,'trim',True)
        for j in (-1,0,1):
            opening_geo(f.move(.216*j),.078 if j else .089,2.443,2.61 if j else 2.826,
                        .141,'bell' if not j else 'blind',[(.025,.032,'old'),(.034,.055,'trim')],3)
        spindle(f.p(0,-.028,0),3.402,3.564,.051,0,'trim',5)
    progress('Transept')

def dormer(f,d,z):
    # A low pentagonal roof vent with two little flashings.
    coords=[(-.076,0),(.076,0),(.076,.111),(0,.175),(-.076,.111)]
    p=[f.p(x,d,z+h) for x,h in coords]
    q=[f.p(x,d-.158,z+h-.01) for x,h in coords]
    face(p,'zinc',f.n)
    f.panel(0,d+.002,.082,z+.019,z+.103,'bell')
    for j in range(1,5):
        k=(j+1)%5
        face([p[j],q[j],q[k],p[k]],'slate')
    for i in (-1,1):
        f.beam(.09*i,d+.007,z+.101,0,d+.007,z+.177,.023,.028,'zinc')

def roofs():
    group('Roof')
    start=W+.884
    left=-1.072
    right=.071
    rnd=random.Random(2019)
    for s in (-1,1):
        # Clipped, uneven margins of the missing sheets. No intact roof behind them.
        def slope(y,v):
            return point(s*RW*(1-v),y,E+v*(RH-E))
        for y0,y1,sign in ((left,start,-1),(right,A,1)):
            last=0.
            for i in range(8):
                v,VV=i/8,(i+1)/8
                off=rnd.uniform(-.082,.098)
                if i==7: off=.0
                a,b=y0+last,y0+off
                # The cut may vary with v. The standing seams retain a constant
                # distance from the gable irrespective of the damaged edge.
                w=.039+abs(y1-y0)/2.86
                face([slope(a,v),slope(y1,v),slope(y1,VV),slope(b,VV)],'scorch',Z,
                     [(.039+last*sign/2.86,v),(w,v),(w,VV),(.039+off*sign/2.86,VV)])
                face([slope(a,v),slope(b,VV),slope(b,VV)-Z*.051,slope(a,v)-Z*.051],'soot',Y*(-sign))
                last=off
        # The transept cuts into the main ridgeline. Narrow lead valleys follow the join.
        for t in (-1,1):
            rt=.739
            y=C+t*rt
            face([point(s*x,Y,h) for x,Y,h in ((0,y,E),(1.745,y,E),(1.745,C,RH),(0,C,RH))],
                 'lead',Z,[(0,0),(.75,0),(.75,1),(0,1)])
            bar(point(s*RW,y,E+.013),point(0,C,RH+.013),.063,.041,'slate')
            bar(point(s*.65,y,E),point(s*1.797,y,E),.05,.062,'zinc')
        bar(point(0,C,RH),point(1.745*s,C,RH),.074,.068,'slate')
        bar(point(s*RW,start,E),point(s*RW,A,E),.052,.061,'slate')
        for y in (-2.167,-1.62,1.799,2.328):
            dormer(Facade(point(0,y),s*X),.515,2.567)
        for t in (-1,1):
            dormer(Facade(point(s*1.166,C),t*Y),.585,2.565)
    for a,b in ((start,left),(right,A)):
        bar(point(0,a,RH+.011),point(0,b,RH+.011),.081,.074,'slate',Z,True)
        bar(point(0,a,RH+.055),point(0,b,RH+.055),.029,.036,'zinc')
    spindle(point(0,A),3.29,3.395,.069,.033,'iron')
    spindle(point(0,A),3.395,3.58,.037,0,'zinc')
    # Charcoaled cavity with damaged purlins, tie beams and distinct broken A-frames.
    block(0,(left+right)/2,1.217,right-left+.36,2.327,2.354,'soot')
    for s in (-1,1):
        for v in (.225,.565):
            x=s*RW*(1-v)
            z=E+v*(RH-E)-.121
            a,b=point(x,left-.102,z),point(x,right+.097,z)
            if (s<0 and v>.5) or (s>0 and v<.4):
                q=a.lerp(b,.51)
                bar(a,q-point(.045,.124,.08),.051,.067,'beam',Z,True)
                bar(q+point(.021,.04,-.114),b,.056,.067,'soot',Z,True)
            else:
                bar(a,b,.061,.061,'beam')
        bar(point(s*.598,left-.104,2.38),point(s*.598,right+.095,2.38),.072,.084,'beam')
    for i in range(10):
        y=mix(left-.037,right+.03,i/9)
        for side in (-1,1):
            p=point(side*.635,y,2.395)
            q=point(0,y+rnd.uniform(-.018,.018),3.249)
            cut={(1,2):.36,(1,3):.56,(-1,3):.73,(1,6):.288,(1,7):.51,(-1,6):.586,(-1,8):.36}.get((side,i))
            if cut:
                tip=p.lerp(q,cut)
                tip.y+=rnd.uniform(-.056,.057)
                tip.z-=.104
                bar(p,tip,.047,.074,'beam',Z,True)
                if i not in (3,6):
                    bar(p.lerp(q,.771),q,.049,.066,'soot',Z,True)
                else:
                    bar(point(0,y-.213,2.43),tip,.055,.061,'beam',Z,True)
            else:
                bar(p,q,.048,.075,'beam',Z,True)
        if i%2==0:
            bar(point(-.604,y,2.403),point(.604,y,2.403),.068,.088,'beam')
            if i!=6: bar(point(0,y,2.411),point(0,y,3.204),.045,.042,'soot')
    for a,b in ((left-.11,left+.33),(right-.33,right+.072)):
        bar(point(0,a,3.208),point(0,b,3.227),.064,.074,'beam',Z,True)
    progress('Broken roof and leadwork')

def spire():
    group('Spire')
    o=point(0,C)
    # Saddle across both roofs, octagonal curb, two stages of open arches.
    spindle(o,2.946,3.32,.487,.331,'soot')
    spindle(o,3.311,3.41,.393,.303,'spire')
    spindle(o,3.405,3.486,.319,.295,'iron',cap=True)
    spindle(o,4.04,4.094,.304,.283,'iron',cap=True)
    spindle(o,4.094,4.207,.296,.216,'spire',cap=True)
    spindle(o,4.536,4.589,.207,.231,'iron',cap=True)
    spindle(o,4.583,4.736,.235,.173,'spire')
    spindle(o,4.736,5.89,.173,.021,'zinc')
    spindle(o,5.863,6.00,.031,0,'iron')
    for i in range(8):
        a=tau*i/8
        n=point(cos(a),sin(a))
        v=point(cos(a+pi/8),sin(a+pi/8))
        f=Facade(o,n)
        # Slender colonnettes at the arrises of each open storey.
        spindle(o+v*.262,3.442,4.077,.036,.03,'zinc',5)
        spindle(o+v*.184,4.166,4.552,.026,.020,'zinc',5)
        for d,r,b,h,t in ((.229,.083,3.817,3.844,.173),(.163,.059,4.34,4.359,.16)):
            g=f.move(d=d)
            opening_geo(g,r,b,h,t,None,[(.021,.019,'zinc'),(.027,-.024,'iron')],3)
            for j in (-1,1):
                g.beam(j*(r+.019),.018,h,0,.048,h+t+.117,.025,.042,'slate')
            spindle(g.p(0,.046,0),h+t+.098,h+t+.205,.023,0,'iron',4)
        for s in (-1,1):
            f.beam(s*.104,.226,3.468,0,.305,3.745,.026,.026,'iron')
        p=o+v*.369
        spindle(p,3.316,3.676,.058,.049,'soot',6)
        spindle(p,3.67,3.719,.066,.061,'zinc',6,cap=True)
        spindle(p,3.718,4.139,.058,0,'zinc',6)
        bar(o+v*.48+Z*3.01,o+v*.331+Z*3.368,.042,.048,'iron')
        bar(o+v*.229+Z*4.576,o+v*.176+Z*4.741,.024,.026,'iron')
        bar(o+v*.175+Z*4.732,o+v*.019+Z*5.899,.017,.021,'iron')
    for z in (4.876,5.205,5.511):
        r=.183-(z-4.736)*.132
        spindle(o,z,z+.023,r,r-.002,'slate',cap=True)
    progress('Crossing spire')

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def surface(name,color=(1,1,1),tex=None):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=.947
    bs.inputs['Metallic'].default_value=0
    if tex:
        t=m.node_tree.nodes.new('ShaderNodeTexImage')
        t.location=(-420,240)
        t.image=tex
        m.node_tree.links.new(t.outputs['Color'],bs.inputs['Base Color'])
    return m

def realize(image):
    mats={name:surface(name,tex=image) for name in ('Stone','Lead','Dark','Paving')}
    scene=bpy.context.scene
    root=bpy.data.objects.new('Paris_NotreDame',None)
    scene.collection.objects.link(root)
    for name,faces in parts.items():
        mesh=bpy.data.meshes.new(name)
        obj=bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        obj.parent=root
        locs={}
        polygons=[]
        uvs=[]
        slots=[]
        indices=[]
        for verts,uv,tag in faces:
            ids=[]
            for p in verts:
                v=tuple(p)
                ids.append(locs.setdefault(v,len(locs)))
            polygons.append(ids)
            uvs.extend(uv)
            if tag in ('lead','slate','zinc','spire','ash','scorch'): mat='Lead'
            elif tag in ('bell','door','lancet','rose','beam','iron','soot'): mat='Dark'
            elif tag=='pave': mat='Paving'
            else: mat='Stone'
            if mat not in slots:
                mesh.materials.append(mats[mat])
                slots.append(mat)
            indices.append(slots.index(mat))
        mesh.from_pydata(list(locs),[],polygons)
        mesh.update()
        layer=mesh.uv_layers.new(name='Atlas')
        layer.uv.foreach_set('vector',[x for p in uvs for x in p])
        mesh.polygons.foreach_set('material_index',indices)
        mesh.update()
        assert not mesh.validate(verbose=True), name
    bpy.context.view_layer.update()
    log('Meshes created',tally())

def export_scene():
    result=bpy.ops.export_scene.gltf(
        filepath=str(GLB),export_format='GLB',export_yup=True,export_apply=True,
        export_texcoords=True,export_normals=True,export_materials='EXPORT',
        export_keep_originals=False,export_image_format='JPEG',export_jpeg_quality=88,
        export_image_quality=88,export_cameras=False,export_lights=False,export_animations=False,
        export_morph=False,export_skins=False,export_extras=False)
    assert 'FINISHED' in result
    share_atlas()
    log('Export',GLB.stat().st_size,'bytes')

def share_atlas():
    # Blender may emit one identical sampler/source pair per material. Coalesce
    # the references, retaining the original binary payload byte for byte.
    blob=GLB.read_bytes()
    jlen=struct.unpack_from('<I',blob,12)[0]
    doc=json.loads(blob[20:20+jlen])
    if len(doc['textures'])==1: return
    assert all(t==doc['textures'][0] for t in doc['textures'])
    doc['textures']=doc['textures'][:1]
    for m in doc['materials']:
        m['pbrMetallicRoughness']['baseColorTexture']['index']=0
    js=json.dumps(doc,separators=(',',':')).encode()
    js+=b' '*(-len(js)%4)
    rest=blob[20+jlen:]
    GLB.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(js)+len(rest),len(js),b'JSON')+js+rest)

def studio():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='CPU'
    sc.cycles.samples=4
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=2
    sc.cycles.diffuse_bounces=1
    sc.cycles.glossy_bounces=0
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.image_settings.color_depth='8'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=.18
    world=bpy.data.worlds.new('Overcast sky')
    world.use_nodes=True
    sc.world=world
    bg=world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value=(.78,.838,.94,1)
    bg.inputs['Strength'].default_value=.86
    sun=bpy.data.lights.new('Soft daylight','SUN')
    sun.energy=2.18
    sun.angle=.495
    sun.color=(1,.957,.883)
    key=bpy.data.objects.new('Daylight',sun)
    sc.collection.objects.link(key)
    key.rotation_euler=point(-.23,.75,-1).to_track_quat('-Z','Y').to_euler()
    # Render context only. A muted apron of large grey setts beyond the plinth.
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.003))
    grd=bpy.context.object
    m=surface('Preview ground')
    grd.data.materials.append(m)
    nn=m.node_tree.nodes
    link=m.node_tree.links.new
    pos=nn.new('ShaderNodeTexCoord').outputs['Object']
    br=nn.new('ShaderNodeTexBrick')
    for k,v in [('Color1',(.132,.135,.137,1)),('Color2',(.161,.161,.155,1)),('Mortar',(.082,.085,.088,1)),
                ('Scale',1),('Mortar Size',.005),('Mortar Smooth',.92),('Bias',.05),('Brick Width',.389),('Row Height',.25)]:
        br.inputs[k].default_value=v
    link(pos,br.inputs['Vector'])
    noise=nn.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=3
    noise.inputs['Detail'].default_value=6
    link(pos,noise.inputs['Vector'])
    blend=nn.new('ShaderNodeMixRGB')
    blend.blend_type='MULTIPLY'
    blend.inputs[0].default_value=.34
    link(br.outputs['Color'],blend.inputs[1])
    link(noise.outputs['Fac'],blend.inputs[2])
    link(blend.outputs[0],nn['Principled BSDF'].inputs['Base Color'])
    cam_data=bpy.data.cameras.new('Orthographic')
    cam_data.type='ORTHO'
    cam=bpy.data.objects.new('View',cam_data)
    sc.collection.objects.link(cam)
    sc.camera=cam
    return sc,cam

def render(sc,cam,filename,az,alt,w,h,margin):
    a,b=math.radians(az),math.radians(alt)
    n=point(sin(a)*cos(b),-cos(a)*cos(b),sin(b))
    rot=((-n).to_track_quat('-Z','Y') if alt!=90 else Z.rotation_difference(Z))
    right=rot@X
    up=rot@Y
    pts=[v.co for obj in sc.objects if obj.name in parts for v in obj.data.vertices]
    def bounds(axis):
        dots=[p.dot(axis) for p in pts]
        return ((max(dots)+min(dots))*.5,max(dots)-min(dots))
    x,sx=bounds(right)
    y,sy=bounds(up)
    cam.location=n*22+right*x+up*y
    cam.rotation_euler=rot.to_euler()
    cam.data.ortho_scale=max(sx,sy*w/h)*max(1,h/w)*margin
    sc.render.resolution_x=w
    sc.render.resolution_y=h
    sc.render.filepath=str(HERE/filename)
    log('Rendering',filename)
    bpy.ops.render.render(write_still=True)

def build():
    clear()
    foundation()
    west()
    nave()
    transept()
    roofs()
    spire()
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        img=bake(Path(tmp))
        realize(img)
        export_scene()
    validate()
    sc,cam=studio()
    render(sc,cam,'preview.png',47,50,1500,1344,1.099)
    render(sc,cam,'preview-top.png',0,90,1040,1488,1.071)
    log('Done')

def glb_info():
    data=GLB.read_bytes()
    magic,ver,size,n,kind=struct.unpack_from('<4sIII4s',data,0)
    assert (magic,ver,size,kind)==(b'glTF',2,len(data),b'JSON')
    assert size<6000000
    doc=json.loads(data[20:20+n])
    assert not any(k in doc for k in ('animations','cameras','skins'))
    assert not any('uri' in buf for buf in doc['buffers'])
    assert len(doc['images'])==1 and len(doc['textures'])==1
    for im in doc['images']:
        assert 'bufferView' in im and 'uri' not in im and im['mimeType']=='image/jpeg'
        bv=doc['bufferViews'][im['bufferView']]
        p=28+n+bv.get('byteOffset',0)
        jpeg=data[p:p+bv['byteLength']]
        assert jpeg[:2]==b'\xff\xd8' and jpeg[-2:]==b'\xff\xd9'
        log('Image',im,'no URI, embedded bytes',len(jpeg))
    assert len(doc['materials'])<=5
    for mat in doc['materials']:
        pbr=mat['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index']==0 and pbr['roughnessFactor']>.90
        assert 'emissiveTexture' not in mat
    counts={}
    for mesh in doc['meshes']:
        cnt=0
        for primitive in mesh['primitives']:
            assert primitive.get('mode',4)==4
            assert 'TEXCOORD_0' in primitive['attributes'] and 'TEXCOORD_1' not in primitive['attributes']
            cnt+=doc['accessors'][primitive['indices']]['count']//3
        counts[mesh['name']]=cnt
    return counts,doc['images'][0]['bufferView'],len(jpeg)

def independent_import():
    clear()
    raw,idx,embedded=glb_info()
    result=bpy.ops.import_scene.gltf(filepath=str(GLB))
    assert 'FINISHED' in result
    sc=bpy.context.scene
    bpy.context.view_layer.update()
    root=sc.objects['Paris_NotreDame']
    assert root.type=='EMPTY' and not root.parent and root.matrix_world.translation.length<1.e-6
    assert set(sc.objects.keys())==set(parts)|{root.name}
    assert len(bpy.data.images)==1 and tuple(bpy.data.images[0].size)==(2048,2048)
    materials=sorted(m.name for m in bpy.data.materials)
    assert materials==['Dark','Lead','Paving','Stone'],materials
    points=[]
    rows=[]
    counts={}
    towers=[0,0]
    for name in [root.name]+list(parts):
        obj=sc.objects[name]
        parent=obj.parent.name if obj.parent else '—'
        count=0
        slots='—'
        if obj.type=='MESH':
            assert obj.parent==root
            mesh=obj.data
            assert len(mesh.uv_layers)==1
            mesh.calc_loop_triangles()
            count=len(mesh.loop_triangles)
            counts[name]=count
            slots=', '.join(m.name for m in mesh.materials)
            for vert in mesh.vertices:
                x,y,z=obj.matrix_world@vert.co
                points.append((x,z,-y))
                if name=='Cathedral' and y<-2.29 and abs(x)>.51:
                    towers[int(x>0)]=max(z,towers[int(x>0)])
        rows.append(f'| {name} | {parent} | {count:,} | {slots} |')
        log(name,'parent',parent,'triangles',count,'materials',slots)
    # The irregular roof cut must not distort the seams farther up the nave.
    roof=sc.objects['Roof'].data
    x0,y0,w,h=rects['scorch']
    lead_uvs=0
    for loop in roof.loops:
        u,v=roof.uv_layers.active.uv[loop.index].vector
        u=(u*SIZE-x0-6)/(w-12)
        v=(v*SIZE-y0-6)/(h-12)
        if -.00001<u<1.00001 and -.00001<v<1.00001:
            y=roof.vertices[loop.vertex_index].co.y
            expected=.039+((-1.072-y) if y<-.6 else (y-.071))/2.86
            assert abs(u-expected)<.00002,'Sheet seam misaligned along the charred edge'
            lead_uvs+=1
    assert lead_uvs>0
    assert counts==raw,(counts,raw)
    total=sum(counts.values())
    assert 17500<=total<=25000
    lo=tuple(min(c) for c in zip(*points))
    hi=tuple(max(c) for c in zip(*points))
    extent=tuple(b-a for a,b in zip(lo,hi))
    log('GLB bytes',GLB.stat().st_size,'triangles',total,'materials',materials)
    log('glTF x, height, z min',lo,'max',hi,'dimensions',extent)
    log('West tower heights',towers)
    assert max(abs(a-b) for a,b in zip(lo+hi,(-3,0,-4.5,3,6,4.5)))<.02
    assert all(abs(h-4)<.02 for h in towers)
    assert abs(hi[1]-6)<.02
    def fmt(p):
        return ' × '.join(f'{v:.3f}' for v in p)
    table='\n'.join(rows)
    NOTES.write_text(f'''# Notre-Dame de Paris

This static landmark was built in Blender {bpy.app.version_string} and measured after import into a separate factory-startup process. Counts agree with the triangle indices in the binary glTF.

## Export

- **{total:,} triangles** across five meshes, using {total/250:.1f}% of the 25,000 triangle budget.
- **{GLB.stat().st_size:,} bytes** for `notre_dame.glb` including the texture.
- Size in glTF order (x, height, z) is **{fmt(extent)}** tiles. The minimum is {tuple(round(v,4) for v in lo)} and the maximum is {tuple(round(v,4) for v in hi)}.
- The origin is at street level at the centre of the paving. One unit is one tile. The west entrance looks toward +Z and the apse toward −Z.
- The flat west towers reach {towers[0]:.3f} and {towers[1]:.3f} tiles. The spire reaches {hi[1]:.3f} tiles.
- One 2048 × 2048 JPEG ({embedded:,} bytes, quality setting 88) is stored in bufferView {idx}. The image has no URI. All four matte materials sample this atlas on the first and only UV set.
- There are no cameras, lights, animations or external files required at runtime.

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
{table}

## Construction and limits

The script draws and bakes the colour atlas procedurally. Repeated bays and carved profiles share UV regions. The window tracery, louvres, recessed decorative panels, joints, scars and surface dirt use the colour map. The archivolts, rose surrounds, flying arches, raised coping, broken roof, open spire and fallen stone use geometry. The design is an original exterior for the strategy camera. It has no accessible interior or individually sculpted figures.

The overcast lighting and grey paving outside the rectangular plinth belong only to the previews.

## Rebuild and verify

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_notre_dame.py` in this folder. The build exports, launches a fresh Blender to re-import and verify the GLB, updates this file and renders both previews. Run the same command with ` -- --check` appended for the import check alone.
''',encoding='utf-8')
    log('Independent checks passed')

def validate():
    raw,idx,size=glb_info()
    assert raw==tally(), (raw,tally())
    log('Verifying in a new factory-startup process')
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--check'],cwd=str(HERE),check=True)

if __name__=='__main__':
    if CHECK: independent_import()
    else: build()
