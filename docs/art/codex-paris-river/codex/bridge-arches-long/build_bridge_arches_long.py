"""Paris river kit • long crossing. Run in Blender 5.3, with factory startup.
The base colour bake runs in UV space, directly into a single sRGB image.
No scene or texture inputs. All coordinates in the builder are Blender XYZ.
"""
import bpy
import os
import sys
import math
import random
import struct
import json
import time
from array import array
from pathlib import Path
from math import floor, sqrt, cos, sin, pi, hypot, atan2
from mathutils import Vector

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
GLB = HERE / 'bridge-arches-long.glb'
NOTES = HERE / 'NOTES.md'
ROOT = 'Paris_BridgeArchesLong'
START = time.monotonic()

def say(*args):
    print('%5.1fs' % (time.monotonic() - START), *args, flush=True)

# The crown has a short central key and shallow shoulders. The curvature
# tightens into almost vertical haunches to fit the height of the kit.
PITCH = 3.38
ARCHES = [i * PITCH for i in range(-2, 3)]
PIERS = [(i + .5) * PITCH for i in range(-2, 2)]
# (offset, soffit depth, outer radius in plan, outer depth)
PROFILE = [(.14,.55,.17,.323),(.40,.606,.47,.364),
           (.67,.717,.79,.501),(.895,.91,1.068,.748),
           (1.065,1.19,1.268,1.067),(1.168,1.55,1.391,1.487),
           (1.216,2.03,1.444,2.009),(1.236,2.65,1.465,2.642),
           (1.24,3.40,1.47,3.40)]
ARC = [.14]
for a,b in zip(PROFILE,PROFILE[1:]):
    ARC.append(ARC[-1]+hypot(b[0]-a[0], b[1]-a[1]))
HALF = ARC[-1]
# Radiating bed joints, common to the ring and the barrel.
JOINT = (HALF - .14) / 11

def clamp(t):
    return min(1.,max(0.,t))

def smooth(a,b,x):
    f=clamp((x-a)/(b-a))
    return f*f*(3-2*f)

def rim(dist, width):
    a=max(0., 1.-abs(dist)/width)
    return a*a

def edge(t, period=1.0):
    return abs(t-period*floor(t/period+.5))

def mix(a,b,f):
    return tuple(x+f*(y-x) for x,y in zip(a,b))

def tone(c,d):
    return (c[0]+d,c[1]+d,c[2]+d)

rng = random.Random(1706)
G=[rng.uniform(-1,1) for _ in range(65536)]
def hash2(x,y):
    return G[(x*353+y*9611)&65535]

def noise(x,y,rep=256):
    i=floor(x)
    j=floor(y)
    a=x-i
    b=y-j
    a=a*a*(3-2*a)
    b=b*b*(3-2*b)
    k=(j&255)<<8
    l=(k+256)&65535
    i0=i%rep
    i1=(i+1)%rep
    return ((G[k+i0]*(1-a)+G[k+i1]*a)*(1-b)
            +(G[l+i0]*(1-a)+G[l+i1]*a)*b)

def mottling(u,v,periodic=False):
    # Low frequency wash, mineral variations, pits and dark abrasion.
    return (noise(u*3,v*3,3 if periodic else 256)*6+
            noise(u*12,v*12,12 if periodic else 256)*5+
            noise(u*34,v*34,34 if periodic else 256)*4+
            rng.uniform(-5,4))

def grout(dist):
    return 61*rim(dist,.019)+12*rim(dist,.049)

def masonry(u,d,kind=0):
    # The quay tile repeats exactly at integer coordinates, including
    # the vertical grime and flood stain. d measures down from the deck.
    quay=kind==0
    if quay:
        u%=1.
    p=d/.35
    row=floor(p)
    q=2*u+.5*(row%2)
    block=floor(q)
    rnd=hash2(block%2 if quay else block,row)
    bed=edge(d,.35)
    perp=.5*edge(q)
    dist=min(bed,perp)
    wash=noise(u*7, d*1.2, 7 if quay else 256)
    drip=noise(u*21,d*1.45,21 if quay else 256)
    patina=mottling(u,d,quay)+9*rnd
    patina-=grout(dist+noise(u*40,d*40,40 if quay else 256)*.0026)
    patina-=max(0,wash+drip*.53)*24
    # Recesses and the projecting courses catch runoff.
    if kind==2:
        patina-=44*rim(d-.316,.33)+28*rim(d-3.40,.20)
        patina-=12*smooth(2,3.4,d)
        patina-=max(0,drip)*21*(1-smooth(.32,1.8,d))
    else:
        patina-=32*rim(d-.35,.25)+49*rim(d-3.49,.22)*(kind==1)
    base=mix((208,198,174),(146,140,126),.72*smooth(.6,5.25,d))
    if d>4.12:
        stain=d+.08*wash+.038*drip
        base=mix(base,(113,115,98),.88*smooth(4.28,5.23,stain))
        base=mix(base,(79,85,72),smooth(5.228,5.273,d))
        patina-=12*rim(stain-4.64,.046)+9*rim(stain-5.09,.03)
        patina*=1-.42*smooth(4.5,5.45,d)
        moss=smooth(4.3,5.18,d)*smooth(-.6,.7,drip+.4*wash)*rim(dist,.061)
        base=mix(base,(94,107,69),moss)
    return tone(base,patina)

def divs(s):
    return min(abs(abs(s)-.14),edge(abs(s)-.14,JOINT) if abs(s)>.14 else 1.)

def ring(s,v):
    # v runs from the reveal out to the spandrel.
    k=floor((abs(s)-.14)/JOINT)
    d=divs(s)
    w=mottling(s,v)+11*hash2(k,31)-grout(d)*1.20
    w-=18*abs(s)/HALF+16*max(0,noise(s*12,2*v))
    w-=24*rim(v-.237,.055)+38*rim(v,.06)
    return tone((216,205,180),w)

def soffit(x,s):
    t=2.745-abs(x)
    k=floor((abs(s)-.14)/JOINT)
    d=min(divs(s),edge(x+.25*(k%2),.5))
    w=mottling(x,s)+hash2(k,floor(2*x+.5*(k%2)))*8-grout(d)*.8
    w-=max(0,noise(2*x,16*s)+.38*noise(6*x,39*s))*24
    w-=16*rim(t-.17,.24)
    return tone(mix((157,146,126),(97,92,82),smooth(.015,1.97,t)),w)

# A few branching fractures, baked as dark recesses. The same helper is
# used for small damage to the paving and the chipped spandrel.
def fissures(start,length,angle,steps,seed):
    r=random.Random(seed)
    seg=[]
    u,v=start
    for i in range(steps):
        a=angle+r.uniform(-.72,.72)
        b=u+length*cos(a)/steps
        c=v+length*sin(a)/steps
        seg.append((u,v,b-u,c-v,(steps-i)/steps))
        if i in (3,7):
            seg+=fissures((u,v),length*.29,a+1.21,3,seed+i)
        u,v=b,c
    return seg

def crack(u,v,lines,scale=1.):
    f=0.
    for x,y,a,b,w in lines:
        if abs(u-x)>abs(a)+.026 or abs(v-y)>abs(b)+.026:
            continue
        h=clamp(((u-x)*a+(v-y)*b)/(a*a+b*b))
        d=hypot(u-x-h*a,v-y-h*b)
        f=max(f,rim(d,(.012+.011*w)*scale))
    return f

SCAR_LINES=sum([fissures((.249,.823),.24+.18*sin(i*7.2)**2,i*1.39,9,i+90)
                for i in range(5)],[])
def spandrel(u,d,which):
    c=masonry(u,d,2)
    wash=noise(11*u+which*3,d*2.2)+.52*noise(39*u,d*4)
    stain=12*wash-11*max(0,noise(u*23+which*4,d*.9))
    # Shadow around the blind arched tablet and at the outer edge of the ring.
    dist=hypot(u,max(0,1.57-d))-.35
    stain-=28*rim(dist,.12)
    for a,b in zip(PROFILE,PROFILE[1:]):
        if d<=b[3]:
            s=a[2]+(b[2]-a[2])*clamp((d-a[3])/(b[3]-a[3]))
            stain-=34*rim(1.69-u-s,.15)
            break
    c=tone(c,stain*smooth(.00,.16,u))
    if which==2 and d<1.7:
        n=noise(u*19,d*19)+.43*noise(u*53,d*53)
        plume=max(0,.91-d)
        char=clamp(.76-plume*.87)*rim(u-.249-.31*plume,.23+plume*.72)
        c=mix(c,(54,53,48),clamp(char*(1+.52*wash+.18*n)))
        for x,y,r in [(.249,.823,.135),(.47,.643,.053),(.122,1.027,.045),
                      (.486,.848,.023),(.331,1.045,.027),(.093,.651,.031)]:
            radius=hypot(u-x,d-y)/r*(1+.23*n)
            c=tone(c,-43*rim(radius-.97,1.36)-32*rim(radius-1.39,.63))
            if radius<1:
                c=mix(c,tone((76,71,61),n*21+((d-y)/r)*43),smooth(1,.68,radius))
        c=tone(c,-71*crack(u,d,SCAR_LINES))
    return c

def flags(u,t):
    # Kerb, then alternating stretches of limestone flagging.
    t%=6
    i=0 if u<.142 else min(3,1+floor((u-.142)/.286))
    x=(u if i==0 else u-.142-(i-1)*.286)
    w=.142 if i==0 else .286
    length=(.5,.4,.50,.40)[i]
    p=t/length+.5*(i%2)
    seam=min(x,w-x,edge(p)*length)
    m=hash2(i+40,floor(p)%int(round(6/length)))
    wear=mottling(t%1,u,True)+11*m+4*noise(t*3,u*5,18)
    wear-=grout(seam+noise(t*41,u*41,246)*.002)*.91
    wear-=26*rim(u-.70,.19)+17*rim(u-.951,.08)
    wear-=14*rim(u,.054)
    return tone((156,148,132) if i==0 else (126,121,110),wear)

ROAD_CRACKS=[(x,y,fissures((x,y),s,a,14,i+12)) for i,(x,y,s,a) in
             enumerate([(-1.80,1.60,.90,.43),(1.8,3.60,.66,2.33),
                        (-1.31,6.37,.45,1.44),(.48,7.44,.61,-1.1)])]
def roadway(x,t):
    # Longitudinal gutters are part of the road surface, at street level.
    a=abs(x)
    t%=9
    if a>1.79:
        j=min(1,floor((a-1.79)/.105))
        p=t/.16666666666666666+.5*j
        d=min(.105*edge((a-1.79)/.105),edge(p)/6)
        w=hash2(2*j+(x<0),floor(p)%54)*12+mottling(t%1,x,True)
        w-=grout(d)*.92+17*rim(2-a,.048)
        return tone((104,100,92),w)
    fade=smooth(.08,.56,min(t,9-t))
    cloud=noise(t*2,x*2,18)+.54*noise(t*5,x*5,45)+.27*noise(t*9,x*9,81)
    aggregate=noise(t*24,x*24,216)
    grain=rng.uniform(-11,9)+5*aggregate
    if grain<-10:
        grain-=4
    # Old patches of slightly different aggregate. Keep the lane unmarked.
    w=grain+fade*(7*cloud+4*noise(t*13,x*13,117))
    w-=smooth(.38,.47,noise(t*1.2+53,x*1.8)+.14*aggregate)*fade*6
    w+=max(0,1-abs(a-.93)*2.15)*3
    w-=smooth(1.45,1.79,a)*(13+7*cloud)+19*rim(1.79-a,.046)
    for u,v,ls in ROAD_CRACKS:
        if abs(u-x)<1 and abs(v-t)<1:
            w-=32*crack(x,t,ls,1.18)
    return tone((75,77,79),w)

def mould(u,v,kind):
    # Unrolled mouldings. Dark arrises and leached joints are in the bake.
    w=mottling(u%1,v,True)+7*hash2(floor(u*2)%2,kind+300)
    w-=grout(edge(u,.5))*.86
    if kind==0:
        w-=15+24*rim(v-.133,.084)+35*rim(v-.41,.12)
        w-=31*rim(v-.61,.08)+40*smooth(.45,.73,v)
        w-=max(0,noise(u*16,v*2,16))*28
    elif kind==1:
        w-=28*rim(v-.105,.048)+21*rim(v-.398,.059)
        w-=33*rim(v-.498,.046)+12*rim(v-.26,.17)
    else:
        w-=18*rim(v-.24,.06)+25*rim(v-.35,.08)+34*rim(v-.61,.11)
        w-=max(0,noise(u*13,v*2,13))*21
    return tone((209,199,177),w)

def tablet(u,d):
    r=hypot(u,max(0,.357-d))
    w=mottling(u,d)+4*noise(18*u,d)
    w-=27*rim(r-.261,.036)+15*rim(r-.207,.046)
    w-=grout(edge(d-.357,.35))*.7*(d>.16)
    w-=19*rim(d-1.72,.22)+19*rim(d,.24)
    w-=max(0,noise(23*u,2*d))*16
    return tone((200,191,171),w)

def dressed(u,v):
    return tone((207,197,175),mottling(u,v)-19*max(0,noise(u*13,v*1.8))
                -9*noise(3*u,v)-13*rim(v-.14,.14))

def details(u,v):
    # Broadly dressed facing stones with a fine recessed rectangular panel.
    x=min(u,.42-u)
    y=min(v,.31-v)
    d=min(x,y)
    w=mottling(u,v)-25*rim(d,.032)-31*rim(d-.056,.019)
    w-=12*smooth(.05,.08,d)
    return tone((205,196,175),w)

def metal(u,v):
    rust=max(0,noise(u*18,v*20)+.42*noise(u*42,v*37))
    rust*=.12+.49*rim(edge(v,.24),.081)
    return tone(mix((43,48,45),(114,69,42),rust),mottling(u,v)*.71)

def glass(u,v):
    # Cold, unlit glass with black iron glazing bars.
    d=min(u,.122-u,v,.19-v)
    return mix((38,43,41),tone((177,183,172),mottling(u,v)-v*100),
               smooth(.002,.018,d))

def spindle(u,v):
    return tone((198,187,163),mottling(u,v)-35*rim(v-.02,.042)
                -37*rim(v-.128,.08)-12*rim(edge(u,.086),.033))

# Pixel rectangles are allocated explicitly. The domain of each chart is
# measured in tiles. Eight pixels of dilation isolate neighbouring charts.
CHARTS={}
def chart(name,box,domain,shader,pad=8):
    CHARTS[name]=(box,domain,shader,pad)

chart('road',(0,0,336,736),(-2,0,2,9),roadway)
chart('vault',(336,0,464,592),(-2.745,-HALF,2.745,HALF),soffit)
chart('quay',(800,0,96,464),(0,0,1,5.6),masonry)
chart('walk',(896,0,96,496),(0,0,1,6),flags)
for i in range(3):
    chart('wall'+str(i),(336+i*160,592,160,272),(0,.20,1.69,3.4),
          lambda x,y,j=i: spandrel(x,y,j))
chart('pier',(816,496,208,240),(0,3.2,2.25,6),lambda x,y:masonry(x,y,1))
chart('ring',(0,736,336,48),(0,0,HALF,.24),ring)
chart('frieze',(0,784,336,80),(0,0,4,.8),lambda x,y:mould(x,y,0))
chart('rail',(0,864,336,64),(0,0,4,.60),lambda x,y:mould(x,y,1))
chart('bands',(0,928,336,96),(0,0,4,1.),lambda x,y:mould(x,y,2))
chart('stone',(336,864,224,160),(0,0,2.6,1.8),dressed)
chart('tablet',(560,864,96,160),(-.50,0,.5,1.8),tablet)
chart('iron',(656,864,160,160),(0,0,1.8,1.8),metal)
chart('block',(816,736,64,48),(0,0,.42,.31),details,6)
chart('spindle',(880,736,64,48),(0,0,.344,.154),spindle)
chart('glass',(944,736,48,48),(0,0,.122,.19),glass)
chart('course',(816,784,208,80),(0,0,2.4,.8),lambda u,d:masonry(u,d+2.8,2))
chart('cap',(816,864,208,160),(0,0,2.4,1.8),
      lambda u,v:tone(dressed(u,v),-grout(edge(u,.5))*.71-14*rim(v-.4,.17)))

def uv(key,p):
    (x,y,w,h),(l,b,r,t),_,g=CHARTS[key]
    a=(p[0]-l)/(r-l)
    f=(p[1]-b)/(t-b)
    if not (-.001<a<1.001 and -.001<f<1.001):
        raise ValueError((key,p,a,f))
    return ((x+g+a*(w-g*2))/1024,(y+g+f*(h-2*g))/1024)

def bake():
    say('Baking base colour in atlas space')
    img=bpy.data.images.new('Seine limestone',width=1024,height=1024,alpha=False)
    img.colorspace_settings.name='sRGB'
    pix=array('f',[.49,.46,.41,1.])*1024**2
    claimed=set()
    for key,((x,y,w,h),(l,b,r,t),fn,g) in CHARTS.items():
        cells={(i,j) for i in range(x,x+w,8) for j in range(y,y+h,8)}
        assert not (claimed & cells), key
        claimed.update(cells)
        nx=w-2*g
        ny=h-2*g
        for j in range(ny):
            v=b+(j+.5)/ny*(t-b)
            start=4*((y+g+j)*1024+x+g)
            for i in range(nx):
                u=l+(i+.5)/nx*(r-l)
                clr=fn(u,v)
                at=start+i*4
                for k in range(3):
                    pix[at+k]=clamp(clr[k]/255.)
            pix[start-4*g:start]=pix[start:start+4]*g
            end=start+4*nx
            pix[end:end+4*g]=pix[end-4:end]*g
        for j in range(g):
            for src,dest in [(g,j),(h-1-g,h-1-j)]:
                i=4*((y+src)*1024+x)
                a=4*((y+dest)*1024+x)
                pix[a:a+w*4]=pix[i:i+w*4]
    img.pixels.foreach_set(pix)
    img.update()
    jpeg=HERE / '.bridge_basecolor.jpg'
    img.file_format='JPEG'
    img.save(filepath=str(jpeg),quality=88)
    bpy.data.images.remove(img)
    img=bpy.data.images.load(str(jpeg))
    img.name='Seine_Limestone_1024'
    img.pack()
    jpeg.unlink()
    say('Baked and packed JPEG',len(img.packed_file.data),'bytes')
    return img

def material(name,img,rough,metallic=0):
    mat=bpy.data.materials.new(name)
    mat.use_backface_culling=True
    nt=mat.node_tree
    bsdf=nt.nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value=rough
    bsdf.inputs['Metallic'].default_value=metallic
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=img
    tex.location=(-530,300)
    nt.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
    return mat

X=(1,0,0)
Y=(0,1,0)
Z=(0,0,1)
DOWN=(0,0,-1)
def normal(axis,sign):
    return tuple(sign if i==axis else 0 for i in range(3))

def rect(u,v,w,h):
    return [(u,v),(u+w,v),(u+w,v+h),(u,v+h)]

class Part:
    def __init__(self,name,materials):
        self.name=name
        self.materials=materials
        self.verts=[]
        self.index={}
        self.polys=[]
        self.tex=[]
        self.slots=[]
        self.n=0

    def vertex(self,v):
        # Shared coordinates weld without losing loop UVs or flat normals.
        v=tuple(round(x,7) for x in v)
        if v not in self.index:
            self.index[v]=len(self.verts)
            self.verts.append(v)
        return self.index[v]

    def face(self,pts,direction,key,st,slot=0):
        assert len(pts)==len(st)
        ids=[self.vertex(v) for v in pts]
        assert len(set(ids))==len(ids),pts
        coords=[uv(key,p) for p in st]
        a,b,c=(Vector(v) for v in pts[:3])
        n=(b-a).cross(c-a)
        dp=n.dot(Vector(direction))
        if abs(dp)<1.e-10:
            raise ValueError(('bad normal',pts,direction))
        if dp<0:
            ids.reverse()
            coords.reverse()
        self.polys.append(ids)
        self.tex.extend(coords)
        self.slots.append(slot)
        self.n+=len(pts)-2

    def auto(self,pts,direction,key='stone',slot=0):
        # Planar mapping at world scale for individual dressed stones.
        a,b,c=(Vector(v) for v in pts[:3])
        ex=(b-a).normalized()
        ey=ex.cross((c-a).cross(ex)).normalized()
        s=[((Vector(p)-a).dot(ex),(Vector(p)-a).dot(ey)) for p in pts]
        u=min(p[0] for p in s)
        v=min(p[1] for p in s)
        st=[(p[0]-u+.15,p[1]-v+.17) for p in s]
        self.face(pts,direction,key,st,slot)

    def object(self,parent,materials):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.verts,[],self.polys)
        me.update()
        assert not me.validate(verbose=True)
        ob=bpy.data.objects.new(self.name,me)
        bpy.context.collection.objects.link(ob)
        ob.parent=parent
        for name in self.materials:
            me.materials.append(materials[name])
        me.polygons.foreach_set('material_index',self.slots)
        lay=me.uv_layers.new(name='UVMap')
        lay.uv.foreach_set('vector',array('f',(v for pt in self.tex for v in pt)))
        me.calc_loop_triangles()
        assert len(me.loop_triangles)==self.n
        return ob

S=Part(ROOT+'_Stone',['Stone','Paving'])
I=Part(ROOT+'_Iron',['Iron'])

def tile_run(a,b,limit=4,repeat=1):
    # Start on the same texture phase regardless of where a run was cut.
    while b-a>.00001:
        u=a%repeat
        if abs(u-repeat)<.00001: u=0
        end=min(b,a+limit-u)
        yield a,end,u,u+end-a
        a=end

def strip(side,a,b,section,key,axis=0,period=4,slot=0):
    """Run a (distance from centre, height, atlas V) section along Y or X.
    The contour travels from the upper inside, out, then down and back in.
    """
    def pt(q,y):
        return (side*q[0],y,q[1]) if axis==0 else (y,side*q[0],q[1])
    for y0,y1,u,v in tile_run(a,b,period):
        for q,r in zip(section,section[1:]):
            dz=q[1]-r[1]
            dx=r[0]-q[0]
            n=(side*dz,0,dx) if axis==0 else (0,side*dz,dx)
            S.face([pt(q,y0),pt(q,y1),pt(r,y1),pt(r,y0)],
                   n,key,[(u,q[2]),(v,q[2]),(v,r[2]),(u,r[2])],slot)

def box(x,y,z,dx,dy,dz,top=True,bottom=False,panel=False):
    for side in [-1,1]:
        for axis in [0,1]:
            a=x+side*dx/2
            b=y+side*dy/2
            if axis==0:
                pts=[(a,y-dy/2,z),(a,y+dy/2,z),(a,y+dy/2,z+dz),(a,y-dy/2,z+dz)]
            else:
                pts=[(x-dx/2,b,z),(x+dx/2,b,z),(x+dx/2,b,z+dz),(x-dx/2,b,z+dz)]
            if panel:
                S.face(pts,normal(axis,side),'block',rect(0,0,.42,.31))
            else:
                S.auto(pts,normal(axis,side))
    for level,direction in [(z+dz,Z)]*top+[(z,DOWN)]*bottom:
        S.auto([(a,b,level) for a,b in rect(x-dx/2,y-dy/2,dx,dy)],direction)

def deck():
    for i in [-9,0]:
        S.face([(x,y+i,0) for x,y in rect(-2,0,4,9)],Z,'road',
               rect(-2,0,4,9) if i else rect(2,0,-4,9),1)
    for side in [-1,1]:
        for y0 in [-9,-3,3]:
            st=rect(0,0,1,6)
            S.face([(side*(2+u),y0+v,.055) for u,v in st],Z,'walk',st,1)
            S.face([(side*2,y0+v,.055-u) for u,v in rect(0,0,.055,6)],
                   (-side,0,0),'walk',rect(0,0,.055,6),1)
        # Moulded deck cornice ends at the two quay lines.
        strip(side,-8,8,[(3,.055,0),(3,-.048,.103),(2.959,-.081,.153),
                (2.944,-.154,.23),(2.883,-.21,.312),(2.838,-.21,.357),
                (2.838,-.256,.403),(2.782,-.302,.476),
                (2.707,-.302,.551),(2.65,-.32,.611)],'frieze')
        for end in [-1,1]:
            S.face([(side*x,end*9,z) for x,z in rect(2,0,1,.055)],
                   (0,end,0),'bands',rect(0,.34,1,.055))
            # Flat ends of the cornice at the joint with the quay section.
            rim=[(3,-.06),(2.959,-.081),(2.944,-.154),(2.883,-.21),
                 (2.838,-.21),(2.838,-.256),(2.782,-.302),
                 (2.707,-.302),(2.65,-.32),(2.65,-.06)]
            S.face([(side*x,end*8,z) for x,z in rim],
                   (0,end,0),'stone',[(x-2.4,.6+z) for x,z in rim])

def quay():
    # Cordon projects .06 all the way to the land/water boundary.
    for side in [-1,1]:
        for axis,edge0 in [(0,3),(1,8)]:
            ranges=[(-9,-8.06),(8.06,9)] if axis==0 else [(-2.94,2.94)]
            for a,b in ranges:
                for lo,hi,u,v in tile_run(a,b,1):
                    # At a landward side the section recedes 0.06 tiles from x=3.
                    # At the river wall it recedes 0.06 tiles behind |y|=8.
                    q=edge0+(.06 if axis else -.06)
                    st=[(u,0),(v,0),(v,5.60),(u,5.60)]
                    pts=[(side*q,lo+s-u,-d) if not axis else (lo+s-u,side*q,-d)
                         for s,d in st]
                    S.face(pts,normal(axis,side if not axis else -side),'quay',st)
                sign=1 if axis==0 else -1
                section=[(q,-.25,.235),(q+.043*sign,-.25,.278),
                         (edge0,-.273,.307),(edge0,-.314,.348),
                         (q+.038*sign,-.339,.38),(q,-.35,.42)]
                if axis:
                    section=section[::-1]
                strip(side,a,b,section,'bands',axis)
        for a,b in [(-9,-8),(8,9)]:
            strip(side,a,b,[(2.68,.055,.01),(2.68,.24,.195)],'bands')
            strip(side,a,b,[(2.94,.24,.455),(2.94,0,.695)],'bands')
            strip(side,a,b,[(3,.055,.695),(3,0,.755),(2.94,0,.815)],'bands')
            strip(side,a,b,[(2.68,.24,.02),(2.64,.24,.06),(2.64,.30,.12),
                           (3,.30,.48),(3,.24,.54),(2.94,.24,.60)],'rail')
            y=a if a>0 else b
            S.auto([(side*x,y,z) for x,z in rect(2.68,.055,.26,.185)],
                   (0,-y,0))
            S.auto([(side*x,y,z) for x,z in rect(2.64,.24,.36,.06)],
                   (0,-y,0))
        # Flush rear and underside of the abutment. No moulding returns
        # across the mating plane with the land tile.
        for lo,hi,u,v in tile_run(-2.94,2.94,1):
            st=[(u,0),(v,0),(v,5.60),(u,5.60)]
            S.face([(lo+s-u,side*9,-d) for s,d in st],(0,side,0),'quay',st)
            S.auto([(x,side*y,-5.6) for x,y in rect(lo,8.06,hi-lo,.94)],DOWN)
        for across in [-1,1]:
            for x,z,dx,dz in [(2.68,.055,.26,.185),(2.64,.24,.36,.06)]:
                S.auto([(across*q,side*9,h) for q,h in rect(x,z,dx,dz)],(0,side,0))
            S.auto([(across*2.745,side*y,z) for y,z in [(8.06,-3.4),
                (7.963,-3.4),(7.963,-3.477),(8.06,-3.53)]],(across,0,0))
        # Edge of the abutment slab below the roadway, behind the outer arch.
        strip(side,-3,3,[(8,0,.01),(8,-.06,.07),(8.06,-.06,.13)][::-1],
              'bands',1)
        # A short quoin closes the external corner above each end arch.
        for across in [-1,1]:
            for depth1,depth2 in [(.32,.70),(.70,1.05),(1.05,1.36)]:
                x=2.726 if depth1==.70 else 2.719
                S.face([(across*x,side*y,-d) for y,d in rect(7.845,depth1,.215,depth2-depth1)],
                       (across,0,0),'quay',rect(.025,depth1,.215,depth2-depth1))
                S.auto([(across*a,side*7.845,-d) for a,d in rect(2.65,depth1,x-2.65,depth2-depth1)],
                       (0,-side,0))
                for d,n in [(depth1,Z),(depth2,DOWN)]:
                    if depth1==.70 or d in (.32,1.36):
                        S.auto([(across*a,side*y,-d) for a,y in rect(2.65,7.845,x-2.65,.215)],n)
        # The narrow land impost supports the last springer.
        strip(side,-2.745,2.745,[(8.06,-3.40,.20),(7.963,-3.40,.297),
              (7.963,-3.477,.374),(8.06,-3.53,.485)][::-1],'bands',1)

def arches():
    for i,cy in enumerate(ARCHES):
        # The rings are let into the barrel, with a proud front face and
        # an inclined upper fillet. Do not duplicate the hidden soffit.
        for hand in [-1,1]:
            p=[(0,.55,0,.323,0)]+[(*q,s) for q,s in zip(PROFILE,ARC)]
            for k,(a,b) in enumerate(zip(p,p[1:])):
                ya,za,ra,ha,sa=a
                yb,zb,rb,hb,sb=b
                ua,ub=cy+hand*ya,cy+hand*yb
                va,vb=cy+hand*ra,cy+hand*rb
                S.face([(x,y,-z) for y,z in [(ua,za),(ub,zb)]
                        for x in ([-2.745,2.745] if y==ua else [2.745,-2.745])],
                       (0,-hand*(zb-za),ya-yb),'vault',
                       rect(-2.745,hand*sa,5.49,hand*(sb-sa)))
                for side in [-1,1]:
                    xf=2.745*side
                    xw=2.65*side
                    S.face([(xf,ua,-za),(xf,ub,-zb),(xf,vb,-hb),(xf,va,-ha)],
                           (side,0,0),'ring',rect(sa,0,sb-sa,.24))
                    S.face([(xf,va,-ha),(xf,vb,-hb),(xw,vb,-hb),(xw,va,-ha)],
                           (0,hand*(hb-ha),rb-ra),'bands',rect(sa,.34,sb-sa,.095))
                    which=(i+(side<0)+(hand<0))%2
                    if (i,side,hand) in [(2,1,1),(1,-1,-1)]:
                        which=2
                    chart='wall'+str(which)
                    S.face([(xw,va,-ha),(xw,vb,-hb),(xw,vb,-.32),(xw,va,-.32)],
                           (side,0,0),chart,[(1.69-ra,ha),(1.69-rb,hb),
                                              (1.69-rb,.32),(1.69-ra,.32)])
            # Flat wall between the springing stones, split at the pier axis.
            if 0<=i+hand<5:
                for side in [-1,1]:
                    key='wall'+str((i+(hand<0)+(side<0))%2)
                    if (i,side,hand) in [(2,1,1),(1,-1,-1)]:
                        key='wall2'
                    st=rect(0,.32,.22,3.08)
                    S.face([(side*2.65,cy+hand*(1.69-u),-d) for u,d in st],
                           (side,0,0),key,st)
        # Individual projecting trapezoidal keys.
        for side in [-1,1]:
            yz=[(-.177,-.315),(.177,-.315),(.115,-.598),(-.115,-.598)]
            S.face([(side*2.807,cy+y,z) for y,z in yz],(side,0,0),
                   'block',[(.21+y,-z-.30) for y,z in yz])
            for j,n in [(1,Y),(2,DOWN),(3,(0,-1,0))]:
                y,z=yz[j]
                q,h=yz[(j+1)%4]
                S.auto([(side*x,cy+a,b) for x,a,b in [(2.807,y,z),(2.807,q,h),
                        (2.738,q,h),(2.738,y,z)]],n)

def piers():
    for cy in PIERS:
        # The two long sides of the shaft, then the split nose on each end.
        for sign in [-1,1]:
            y=cy+.45*sign
            for a,b,u,v in tile_run(-2.57,2.57,2,1):
                S.face([(a,y,-3.4),(b,y,-3.4),(b,y,-6),(a,y,-6)],
                       (0,sign,0),'pier',[(u,3.4),(v,3.4),(v,6),(u,6)])
        for side in [-1,1]:
            for sign in [-1,1]:
                y=cy+sign*.45
                st=[(0,3.4),(.60,3.4),(.60,6),(0,6)]
                S.face([(2.57*side,y,-3.4),(2.966*side,cy,-3.4),
                        (2.966*side,cy,-6),(2.57*side,y,-6)],
                       (side,sign,0),'pier',st)
            # Small hipped hood and a projecting stone drip edge below it.
            tri=[(side*2.545,cy-.49),(side*3,cy),(side*2.545,cy+.49)]
            for j in range(2):
                a=tri[j]
                b=tri[j+1]
                S.auto([(*a,-3.31),(*b,-3.31),(side*2.545,cy,-3.018)],Z)
                S.face([(*a,-3.31),(*b,-3.31),(*b,-3.456),(*a,-3.456)],
                       (side,2*j-1,0),'bands',rect(.17,.18,.68,.146))
            S.auto([(*a,-3.456) for a in tri],DOWN)
        for sign in [-1,1]:
            for a,b,u,v in tile_run(-2.545,2.545):
                for w1,z1,w2,z2 in [(.49,3.31,.49,3.456),(.49,3.456,.45,3.51)]:
                    S.face([(a,cy+sign*w1,-z1),(b,cy+sign*w1,-z1),
                            (b,cy+sign*w2,-z2),(a,cy+sign*w2,-z2)],
                            (0,sign,0),'bands',rect(u,z1-3.15,v-u,z2-z1))
        # Underwater closure.
        outline=[(-2.57,-.45),(2.57,-.45),(2.966,0),(2.57,.45),(-2.57,.45),(-2.966,0)]
        S.face([(x,cy+y,-6) for x,y in outline],DOWN,'stone',
               [(1.3+.4*x,.9+y) for x,y in outline])

def reliefs():
    for side in [-1,1]:
        for cy in PIERS:
            # A blind tablet with an arched head and a bevel around the rim.
            def shape(r):
                return [(-r,-2.945)]+[(-r*cos(a*pi/8),-1.57+r*sin(a*pi/8))
                                     for a in range(9)]+[(r,-2.945)]
            shape0=shape(.357)
            shape1=shape(.307)
            for j in range(len(shape0)-1):
                a,b=shape0[j:j+2]
                c,d=shape1[j:j+2]
                n=(0,a[1]-b[1],b[0]-a[0])
                S.face([(side*x,cy+y,z) for x,(y,z) in [(2.65,a),(2.748,a),
                        (2.748,b),(2.65,b)]],n,'bands',
                        rect(.66,.33,hypot(a[0]-b[0],a[1]-b[1]),.098))
                S.auto([(side*x,cy+y,z) for x,(y,z) in [(2.748,a),(2.801,c),
                        (2.801,d),(2.748,b)]],(side,0,0))
            S.face([(side*2.801,cy+y,z) for y,z in shape1],
                   (side,0,0),'tablet',[(y,-1.213-z) for y,z in shape1])
            box(side*2.745,cy,-3.105,.265,.824,.205,bottom=True)
            box(side*2.75,cy,-2.942,.302,.87,.084,bottom=True)

def pier_caps():
    for side in [-1,1]:
        for cy in PIERS:
            # A solid springing block connects the tablet to the hood.
            for sign in [-1,1]:
                S.auto([(side*x,cy+.40*sign,z) for x,z in
                       rect(2.649,-3.34,.17,.26)],(0,sign,0))
            S.face([(side*2.819,cy+y,z) for y,z in rect(-.4,-3.34,.8,.26)],
                   (side,0,0),'course',rect(.20,.34,.8,-.26))

def baluster(side,y,broken=False):
    # Square turned in section. Each silhouette costs 24 triangles.
    rings=[(.100,.053),(.154,.060),(.236,.029),(.276,.054)]
    if broken:
        rings=rings[:2]
    loops=[]
    for k,(z,r) in enumerate(rings):
        loops.append([(side*2.817+x,y+q,z+(.012*sgn if broken and k else 0))
                    for (x,q),sgn in zip(rect(-r,-r,2*r,2*r),[1,-1,-1.5,.5])])
    for k,(a,b) in enumerate(zip(loops,loops[1:])):
        for i,n in enumerate([(0,-1,0),X,Y,(-1,0,0)]):
            j=(i+1)%4
            S.face([a[i],a[j],b[j],b[i]],n,'spindle',
                   rect(i*.086,(rings[k][0]-.100)*.875,.086,(rings[k+1][0]-rings[k][0])*.875))
    if broken: S.auto(loops[-1],Z)

def balustrades():
    for side in [-1,1]:
        for n,cy in enumerate(ARCHES):
            low=cy-1.50 if n else -8
            high=cy+1.50 if n<4 else 8
            strip(side,low,high,[(2.710,.055,.055),(2.710,.100,.100),
                  (2.924,.100,.314),(2.924,.055,.359)],'rail')
            count=15 if 0<n<4 else 14
            step=(high-low)/count
            damage=side==1 and n==1
            for k in range(count):
                if damage and k in (7,8): continue
                baluster(side,low+(k+.5)*step,damage and k in (6,9))
            intervals=[(low,high)] if not damage else [(low,low+6.04*step),
                                                        (low+9.90*step,high)]
            for a,b in intervals:
                strip(side,a,b,[(2.728,.276,.04),(2.728,.338,.102),(2.906,.338,.28),
                      (2.906,.276,.342),(2.728,.276,.520)],'rail')
            if damage:
                for y,sign in [(intervals[0][1],1),(intervals[1][0],-1)]:
                    S.auto([(side*x,y,z) for x,z in rect(2.728,.276,.178,.062)],
                           (0,sign,0))
        for y in PIERS+[-8.55,8.55]:
            dx=.33 if abs(y)<8 else .346
            box(side*2.809,y,.055,dx,.38,.291,top=False,panel=True)
            box(side*2.809,y,.346,.38,.465,.068,bottom=True)

def lamps():
    # Fluted foot, tapering shaft, neck, six cold glass panes, metal roof.
    profile=[(.414,.129),(.459,.129),(.493,.094),(.553,.081),
             (.589,.052),(.970,.035),(.986,.064),(1.023,.064),
             (1.065,.103),(1.087,.103),(1.272,.136),(1.278,.163),
             (1.304,.163),(1.376,.051),(1.393,.033),(1.448,.012)]
    for side in [-1,1]:
        for cy in [-8.55,8.55]:
            loops=[]
            for z,r in profile:
                loops.append([(2.809*side+r*cos((i+.5)*pi/3),cy+r*sin((i+.5)*pi/3),z)
                             for i in range(6)])
            for k,(a,b) in enumerate(zip(loops,loops[1:])):
                z0,r0=profile[k]
                z1,r1=profile[k+1]
                for i in range(6):
                    j=(i+1)%6
                    n=(cos((i+1)*pi/3),sin((i+1)*pi/3),0)
                    if k==9:
                        key='glass'
                        st=rect(0,0,.122,.19)
                    else:
                        key='iron'
                        s=i*.185
                        st=rect(s,z0-.414,r1,hypot(z0-z1,r1-r0))
                    I.face([a[i],a[j],b[j],b[i]],n,key,st)
            I.auto(loops[-1],Z,'iron')

def geometry():
    for f in (deck,quay,arches,piers,reliefs,pier_caps,balustrades,lamps):
        before=S.n+I.n
        f()
        say(f.__name__,S.n+I.n-before,'triangles, total',S.n+I.n)

def merge_samplers():
    # Blender 5.3 writes a texture descriptor per material even though
    # the source and sampler are shared. Coalesce identical descriptors
    # without changing the JPEG or any of the BIN-relative offsets.
    data=GLB.read_bytes()
    length=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+length])
    assert len(doc['images'])==1 and all(t==doc['textures'][0] for t in doc['textures'])
    doc['textures']=doc['textures'][:1]
    doc['images'][0]['name']='Seine_Limestone_1024'
    for m in doc['materials']:
        m['pbrMetallicRoughness']['baseColorTexture']['index']=0
    blob=json.dumps(doc,separators=(',',':')).encode()
    blob+=b' '*((-len(blob))%4)
    binary=data[20+length:]
    GLB.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(blob)+len(binary),
                                len(blob),b'JSON')+blob+binary)

def glb_data():
    data=GLB.read_bytes()
    magic,ver,size,n,kind=struct.unpack_from('<4sIII4s',data)
    assert magic==b'glTF' and ver==2 and size==len(data) and kind==b'JSON'
    desc=json.loads(data[20:20+n])
    assert len(desc['images'])==len(desc['textures'])==1
    pic=desc['images'][0]
    assert 'bufferView' in pic and 'uri' not in pic and pic['mimeType']=='image/jpeg'
    view=desc['bufferViews'][pic['bufferView']]
    start=28+n+view.get('byteOffset',0)
    jpg=data[start:start+view['byteLength']]
    assert jpg.startswith(b'\xff\xd8') and jpg.endswith(b'\xff\xd9')
    # Inspect the JPEG frame header, independent of Blender's image cache.
    i=2
    while jpg[i:i+2] not in (b'\xff\xc0', b'\xff\xc2', b'\xff\xc1'):
        i+=2+struct.unpack_from('>H',jpg,i+2)[0]
    dims=struct.unpack_from('>HH',jpg,i+5)
    assert dims==(1024,1024)
    assert not any(desc.get(k) for k in ('cameras','animations','skins'))
    assert len(desc['nodes'])==3 and len(desc['meshes'])==2
    assert {m['name'] for m in desc['materials']}=={'Stone','Paving','Iron'}
    for m in desc['materials']:
        pbr=m['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index']==0
        assert pbr.get('roughnessFactor',1)>.7
    counts={}
    lo=[1.e5]*3
    hi=[-1.e5]*3
    for node in desc['nodes']:
        if 'mesh' not in node:
            assert node['name']==ROOT and len(node['children'])==2
            continue
        primitives=desc['meshes'][node['mesh']]['primitives']
        counts[node['name']]=0
        for p in primitives:
            assert p.get('mode',4)==4 and 'TEXCOORD_0' in p['attributes']
            assert 'TEXCOORD_1' not in p['attributes']
            idx=desc['accessors'][p['indices']]
            assert idx['count']%3==0
            counts[node['name']]+=idx['count']//3
            a=desc['accessors'][p['attributes']['POSITION']]
            lo=[min(f,g) for f,g in zip(lo,a['min'])]
            hi=[max(f,g) for f,g in zip(hi,a['max'])]
    say('GLB indices',counts, 'total',sum(counts.values()))
    say('GLB extents XYZ',lo,hi)
    say('JPEG',dims,'bufferView',pic['bufferView'],'uri present:', 'uri' in pic)
    say(GLB.name,size,'bytes')
    assert all(abs(a-b)<.02 for a,b in zip(lo+hi,[-3,-6,-9,3,1.448,9]))
    assert size<1500000 and sum(counts.values())<=8000
    return desc,counts,size,lo,hi,view['byteLength']

def notes(report,checked):
    doc,counts,size,lo,hi,jpeg=report
    state=('Verified against the binary and re-imported in a fresh Blender '+bpy.app.version_string+
           ' process.' if checked else 'Exported. Fresh import pending.')
    content=f"""# Paris · Five-arch river crossing

{state}

| Object | Parent | Materials | Triangles |
| --- | --- | --- | ---: |
| `{ROOT}` (empty) | — | — | 0 |
| `{S.name}` | `{ROOT}` | Stone, Paving | {counts[S.name]:,} |
| `{I.name}` | `{ROOT}` | Iron | {counts[I.name]:,} |
| **Total** | | | **{sum(counts.values()):,}** |

- `bridge-arches-long.glb` is **{size:,} bytes**. The mesh counts use the GLB triangle indices.
- The deck centre is the origin. All transforms are identity. One unit is one tile.
- glTF bounds in X, Y, Z run from ({lo[0]:.3f}, {lo[1]:.3f}, {lo[2]:.3f}) to ({hi[0]:.3f}, {hi[1]:.3f}, {hi[2]:.3f}). The footprint is {hi[0]-lo[0]:.2f} × {hi[2]-lo[2]:.2f} tiles and the total height is {hi[1]-lo[1]:.3f}.
- Blender bounds in X, Y, Z run from (−3, −9, −6) to (3, 9, {hi[1]:.3f}).
- All three materials use UVMap and one {jpeg:,}-byte embedded 1024 × 1024 sRGB JPEG. The image has bufferView {doc['images'][0]['bufferView']} and no URI. The base colour was baked procedurally in UV space at quality 88. Repeated masonry and castings share areas of the atlas.
- The preview uses a 49° orthographic view from the positive X side with a small positive glTF Z offset. The water at −5.25, street surfaces at 0, bank faces, lighting and camera are preview scenery only.

## Design and limitations

The 16-tile opening leaves 2.48 tiles per arch between four 0.90-tile piers. A shallow central curve blends into steeper haunches to meet the crown at −0.55 and the springing at −3.40. The quay parapets continue along the outer land strips, leaving the four-tile road clear. The coping break and snapped balusters are on the positive X side. Lantern glass is unlit. This kit piece omits concealed contact faces where the pavement, rails and underlying masonry meet.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_arches_long.py` in this directory. The script creates the atlas, packs it, exports the model, then invokes a fresh headless Blender to verify the file and render the preview from the import.
"""
    NOTES.write_text(content,encoding='utf-8')

def export():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    geometry()
    img=bake()
    mats={m.name:m for m in [material('Stone',img,.91),material('Paving',img,.96),
                             material('Iron',img,.82,.26)]}
    parent=bpy.data.objects.new(ROOT,None)
    bpy.context.collection.objects.link(parent)
    for p in [S,I]:
        p.object(parent,mats)
    bpy.context.view_layer.update()
    result=bpy.ops.export_scene.gltf(
        filepath=str(GLB),export_format='GLB',check_existing=False,
        export_keep_originals=False, export_apply=True,export_yup=True,
        export_cameras=False,export_lights=False,export_animations=False,
        export_materials='EXPORT',export_image_format='AUTO',
        export_jpeg_quality=88, export_image_quality=88,
        export_texcoords=True,export_normals=True,export_skins=False,
        export_morph=False,export_draco_mesh_compression_enable=False)
    assert 'FINISHED' in result
    merge_samplers()
    report=glb_data()
    assert report[1]=={p.name:p.n for p in (S,I)}
    notes(report,False)

def verify():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    report=glb_data()
    result=bpy.ops.import_scene.gltf(filepath=str(GLB))
    assert 'FINISHED' in result
    bpy.context.view_layer.update()
    objs=bpy.context.scene.objects
    assert {o.name for o in objs}=={ROOT,S.name,I.name}
    v=[]
    total=0
    for o in objs:
        say(o.type,o.name,'parent',o.parent.name if o.parent else None)
        M=o.matrix_world
        assert max(abs(M[i][j]-int(i==j)) for i in range(4) for j in range(4))<1.e-5
        if o.type=='EMPTY':
            assert o.name==ROOT and not o.parent
            continue
        assert o.parent.name==ROOT and o.type=='MESH' and not len(o.modifiers)
        me=o.data
        me.calc_loop_triangles()
        names=[m.name for m in me.materials]
        n=len(me.loop_triangles)
        say('  triangles',n,'materials',names)
        assert n==report[1][o.name] and len(me.uv_layers)==1
        assert set(names)==set(S.materials if o.name==S.name else I.materials)
        v.extend(M@x.co for x in me.vertices)
        total+=n
    lo=[min(pt[a] for pt in v) for a in range(3)]
    hi=[max(pt[a] for pt in v) for a in range(3)]
    say('Reimport total',total,'Blender bounds',lo,hi)
    assert total<=8000 and all(abs(a-b)<.02 for a,b in
                               zip(lo+hi,[-3,-9,-6,3,9,1.448]))
    notes(report,True)
    say('Fresh import passed')

def colour(c):
    return tuple((v/255./12.92 if v/255.<.04045 else ((v/255.+.055)/1.055)**2.4)
                 for v in c)+(1.,)

def preview_mat(name,c):
    m=bpy.data.materials.new(name)
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=colour(c)
    bs.inputs['Roughness'].default_value=.96
    bs.inputs['Specular IOR Level'].default_value=.12
    return m

def scenery(name,pts,mat):
    me=bpy.data.meshes.new(name)
    me.from_pydata(pts,[],[list(range(len(pts)))])
    ob=bpy.data.objects.new(name,me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob

def render():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='CPU'
    sc.cycles.samples=7
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=3
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=1
    sc.render.resolution_x=1800
    sc.render.resolution_y=1050
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.filepath=str(HERE/'preview.png')
    sc.view_settings.view_transform='Standard'
    sc.view_settings.exposure=0
    sc.world=bpy.data.worlds.new('Cloud cover')
    bg=sc.world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value=(.804,.862,.979,1)
    bg.inputs['Strength'].default_value=.82
    river=preview_mat('Water surface',(86,100,94))
    street=preview_mat('Street surface',(74,76,79))
    bank=bpy.data.materials['Stone']
    scenery('Water',[(x,y,-5.25) for x,y in rect(-75,-75,150,150)],river)
    for s in [-1,1]:
        # Single planar street on either bank, with a cutout for the land tile.
        p=[(-60,8.06),(-3,8.06),(-3,9),(3,9),(3,8.06),
           (60,8.06),(60,60),(-60,60)]
        scenery('Street',[(x,s*y,0) for x,y in p[::s]],street)
        # The vertical face of the street plane continues the quay chart.
        for a,b in [(-25,-2.94),(2.94,25)]:
            for start,end,u,v in tile_run(a,b,1):
                st=rect(u,0,v-u,5.6)[::-s]
                wall=scenery('Land face',[(start+x-u,s*8.06,-d) for x,d in st],bank)
                layer=wall.data.uv_layers.new(name='UVMap')
                for i,p in enumerate(st):
                    layer.uv[i].vector=uv('quay',p)
    light=bpy.data.lights.new('Daylight','AREA')
    light.energy=2500
    light.shape='DISK'
    light.size=15
    light.color=(1.,.949,.851)
    ob=bpy.data.objects.new('Daylight',light)
    bpy.context.collection.objects.link(ob)
    ob.location=(9,-7,16)
    ob.rotation_euler=(-ob.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('Overview')
    cam.type='ORTHO'
    camera=bpy.data.objects.new('Overview',cam)
    bpy.context.collection.objects.link(camera)
    sc.camera=camera
    elev=math.radians(49)
    ang=math.radians(11.5)
    direction=Vector((cos(ang)*cos(elev),-sin(ang)*cos(elev),sin(elev)))
    rot=(-direction).to_track_quat('-Z','Y')
    camera.rotation_euler=rot.to_euler()
    pts=[rot.inverted()@Vector((p.co.x,p.co.y,max(p.co.z,-5.25)))
         for name in [S.name,I.name] for p in bpy.data.objects[name].data.vertices]
    left,right=min(p.x for p in pts),max(p.x for p in pts)
    high,low=max(p.y for p in pts),min(p.y for p in pts)
    target=rot@Vector(((left+right)/2,(low+high)/2,0))
    camera.location=target+direction*36
    cam.ortho_scale=max((right-left)*1.115,(high-low)*1.12*sc.render.resolution_x/sc.render.resolution_y)
    say('Rendering',sc.render.filepath,cam.ortho_scale)
    bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    if '--verify' in sys.argv:
        verify()
        render()
    else:
        export()
        import subprocess
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--verify'],
                       cwd=HERE,check=True)
        say('Complete')
