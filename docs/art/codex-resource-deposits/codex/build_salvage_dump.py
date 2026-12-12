"""Paris salvage yard. Run in Blender 5.3.1, factory defaults, no external assets.
The atlas is baked in software, then per-state contact shading is baked into
COLOR_0. Blender's glTF exporter embeds the single JPEG. All dimensions in tiles.
"""
import bpy
from mathutils import Vector as V, Matrix, Euler, noise
from mathutils.bvhtree import BVHTree
import sys
import json
import struct
import random
from math import sin, cos, pi, tau, sqrt, atan2, radians
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent
GLB = HERE / 'salvage_dump.glb'
TEX = HERE / '_salvage_bake.jpg'
PNG = HERE / 'preview.png'
STAGES = ('Full','TwoThirds','OneThird','Empty')
N, PAD = 2048, 1344
G = .015
rng = random.Random(926)
U, pick, ri = rng.uniform, rng.choice, rng.randint
def log(*s):
    print(*s, flush=True)
def limit(a,lo=0.,hi=1.):
    return max(lo,min(a,hi))

# Pixels in this atlas are addressed from the lower left. Long faces have
# their grain in u. Different exposures share a source surface and patina.
swatches = {
    'iron':(61,58,53), 'oxide':(110,65,42),
    'lime':(196,182,153), 'concrete':(141,136,124),
    'zinc':(125,130,132), 'olive':(98,101,78),
    'oak':(137,104,72), 'pine':(172,143,104),
    'brick':(144,86,62), 'char':(46,43,40),
    'ballast':(93,83,72), 'tarmac':(108,103,93),
    'iron_d':(78,73,66), 'oxide_d':(126,81,54),
    'lime_d':(206,193,165), 'concrete_d':(155,151,139),
    'enamel':(132,127,110), 'ochre':(155,114,57),
    'soot':(113,103,89), 'earth':(121,107,89)
}
def patch(i):
    if i<12:
        return PAD+(i%2)*352, (i//2)*341,352,341
    i-=12
    return (i%4)*336, PAD+(i//4)*352,336,352
patches={name:patch(i) for i,name in enumerate(swatches)}
def field(x,y,s=0.):
    return noise.noise((x,y,s),noise_basis='PERLIN_NEW')

def bake_atlas():
    """Surface-space bake. All pigment and weathering are stored in one RGB map."""
    log('Baking the shared 2048px surface atlas')
    r = random.Random(39092)
    rnd, choice, rand = r.uniform, r.choice, r.random
    buf = array('f',[.33,.31,.28,1.])* (N*N)
    def put(i,r,g,b):
        buf[i]=r/255; buf[i+1]=g/255; buf[i+2]=b/255
    def brush(x,y,radius,color,a=1.,rect=None):
        xmin,ymin,xmax,ymax = rect or (4,4,PAD-5,PAD-5)
        for iy in range(max(ymin,int(y-radius)),min(ymax,int(y+radius))+1):
            for ix in range(max(xmin,int(x-radius)),min(xmax,int(x+radius))+1):
                d=(ix-x)**2+(iy-y)**2
                if d > (radius+.45)**2: continue
                k=min(1,radius+.45-sqrt(d))*a
                i=(iy*N+ix)*4
                buf[i]+=k*(color[0]/255-buf[i])
                buf[i+1]+=k*(color[1]/255-buf[i+1])
                buf[i+2]+=k*(color[2]/255-buf[i+2])
    def stroke(x,y,xx,yy,w,color,alpha,rect=None):
        steps=max(1,int(max(abs(xx-x),abs(yy-y))))
        for j in range(steps+1):
            f=j/steps
            brush(x+(xx-x)*f,y+(yy-y)*f,w,color,alpha,rect)
    # Aged Paris setts in broken courses. Bituminous repairs and scars interrupt
    # the bond. Stone dust desaturates and softens the centre of the yard.
    rows=[(rnd(65,94),rnd(0,85)) for _ in range(40)]
    stones=[[rnd(-14,14) for i in range(30)] for j in range(40)]
    stains=[(236,300,93,48),(309,277,45,53),(276,217,41,24),
            (1094,680,52,92),(1049,607,22,52),(331,1031,65,41),
            (803,340,48,30),(787,365,25,25),(182,355,26,19)]
    # Sparse mask for overlapping spills
    oil=array('f',[0.])*PAD**2
    for cx,cy,rx,ry in stains:
        for j in range(cy-2*ry,cy+2*ry):
            for i in range(cx-2*rx,cx+2*rx):
                a=1.-((i-cx)/rx)**2-((j-cy)/ry)**2
                oil[j*PAD+i]=max(oil[j*PAD+i],a+.36)
    for y in range(PAD):
        for x in range(PAD):
            f=field(x*.013,y*.013,4.71)
            m=field(x*.057,y*.057,1.81)
            p=field(x*.193,y*.193,7.12)
            h=field(x*.004,y*.004,2.47)
            grain=(rand()+rand()-1.)
            j=int((y+20+2.1*f+m)/49)
            w,off=rows[j]
            xx=(x+off+f*2+2.1*m)%w
            yy=(y+20+2.1*f+m)%49
            dx,dy=min(xx,w-xx),min(yy,49-yy)
            dist=min(dx,dy,(dx+dy-2)*.68)+p*1.75+grain*.75
            dirt=limit(.67-((x-672)**2+(y-672)**2)/485000+.36*f+.43*h+.13*m,0,.87)
            chip=limit((2.-dist)*.63)
            edge=limit(1.-abs(dist-2.7)*.8)
            tone=stones[j][int((x+off+f*2+m*2.1)/w)]
            tone+=(xx/w-.5)*4+(-44*chip+edge*(11 if xx<w/2 or yy>25 else -6))
            ash=limit(5*(h+.45*f+.21*m+.16*p+.08*grain-.22)-dirt*4)
            level=grain*(22+18*ash)+h*14+f*13+m*14+p*17
            c=(149+tone*(1-ash)-ash*43)*(1.-dirt)+dirt*160+level
            a=oil[y*PAD+x]
            if a>0:
                c-=limit(2.5*(a-.46+.65*f+.31*m+.21*p+.12*grain))*48+12*a
            put((y*N+x)*4,c+6+5*dirt,c-1,c-13+5*ash)
    # Branching cracks run over the joints. One edge catches light.
    def fissure(x,y,angle,k,l):
        for j in range(k):
            angle+=rnd(-.84,.84)
            d=rnd(4,18)
            xx,yy=x+d*cos(angle),y+d*sin(angle)
            stroke(x+.7,y+1.6,xx+.7,yy+1.6,l*.72,(217,207,178),.47)
            stroke(x,y,xx,yy,l*rnd(.52,1.17),(52,49,43),.66)
            if l>1. and rand()<.16:
                fissure(x,y,angle+choice([-1,1]),r.randint(3,10),l*.52)
            x,y=xx,yy
    for _ in range(52):
        fissure(rnd(12,1325),rnd(12,1325),rnd(0,tau),r.randint(6,31),rnd(.66,1.72))
    # Pairs of curving wheel tracks. Each tread is broken up by worn lugs
    # with pale displaced dust running down the outer shoulder.
    for x,y,a,turn,count,opacity in [(730,-60,1.61,.0047,69,.69),
                (1410,390,2.85,-.0049,63,.49),(-60,555,.21,-.0047,49,.46),
                (445,1404,-1.37,-.0037,51,.42)]:
        for q in range(count):
            a+=turn
            dx,dy=cos(a),sin(a)
            x+=dx*12; y+=dy*12
            for t in (-1,1):
                xx=x+dy*t*139; yy=y-dx*t*139
                k=opacity*rnd(.32,1.)*min(1,(count-q)/13)
                for off in (-33,33):
                    u,v=xx+dy*off,yy-dx*off
                    stroke(u,v,u-dx*12,v-dy*12,1.15,(220,207,179),k*.21)
                for off in (-24,-8,8,24):
                    s=1 if off>0 else -1
                    u=xx+off*dy+dx*abs(off)*.33
                    v=yy-off*dx+dy*abs(off)*.33
                    stroke(u-dy*6-dx*2*s,v+dx*6-dy*2*s,u+dy*6+dx*2*s,v-dx*6+dy*2*s,
                        rnd(1.7,3.),(59,55,47),k*.42)
    for _ in range(33):
        x,y=rnd(320,1020),rnd(300,1030)
        a=atan2(y-672,x-672)+rnd(-.47,.47)
        for j in range(r.randint(3,11)):
            dx,dy=cos(a),sin(a)
            x+=dy*rnd(2,10); y-=dx*rnd(2,10)
            d=rnd(32,198)
            stroke(x,y,x+d*dx,y+d*dy,rnd(.52,1.76),choice([(210,195,162),(72,62,53)]),rnd(.14,.43))
    for _ in range(26000):
        x,y=rnd(0,PAD),rnd(0,PAD)
        w=rand()**5*2.2+.41
        if w>1.75: brush(x+1,y-1,w,(62,57,50),.54)
        brush(x,y,w,choice([(200,190,163),(95,82,69),(115,106,91),(186,174,150)]),rnd(.21,.78))
    log('Baked setts, repairs, oil, tracks and scour')
    for name,(ox,oy,w,h) in patches.items():
        base=swatches[name]
        key=name.split('_')[0]
        steel=key in ('iron','oxide','olive','enamel','ochre','zinc')
        timber=key in ('oak','pine')
        for y in range(h):
            for x in range(w):
                f=field(x*.019,y*.019,8.1)
                m=field(x*.061,y*.061,3.46)
                p=field(x*.245,y*.245,3.91)
                g=(rand()+rand()-1.)
                red,green,blue=base
                l=18*f+14*m+14*p+g*20
                if timber:
                    v=y+f*3+1.5*sin(x*.036+y*.017)
                    knot=sqrt(((x-169)*.57)**2+(y-147)**2)
                    v+=6*sin(knot*.33)*max(0,1-knot*.045)
                    l+=34*field(x*.009,v*.28,12.71)+27*field(x*.017,v*.115,2.45)
                    l-=limit((10-knot)*.32)*52
                    if v%45<1.9: l-=34
                elif steel:
                    rust=f+.55*m+.39*p+.17*g
                    weight=limit((rust-(.39 if key=='zinc' else .25))*5.5)
                    if key=='oxide':
                        l+=32*m+22*p+13*g
                        red+=20*f
                        weight=limit((-.19-rust)*5)
                    if weight:
                        tr,tg,tb=(52,47,43) if key=='oxide' else (126,71,40)
                        red+=(tr-red)*weight; green+=(tg-green)*weight; blue+=(tb-blue)*weight
                    l+=field(x*.21,y*.01,4.23)*12
                    if abs(rust-.24)<.032 and key!='zinc': l+=15
                elif key in ('ballast','earth','tarmac'):
                    l+=25*g+25*p+22*m
                    if key!='tarmac':
                        # Fine recessed aggregate, with a pale chipped edge.
                        a=noise.voronoi((x*.088,y*.088,2.28))[0]
                        l+=-32 if a[1]-a[0]<.121 else 18
                else:
                    l+=8*g+11*p-40*limit((-m-.32+p*.44-g*.24)*6)
                    stain=limit((f+.46*m+.23*g-.26)*3.6)
                    l-=stain*(50 if key=='soot' else 24)
                dust=limit((m*.3+p*.26+f+.06)*.44)*(.8 if name.endswith('_d') else .37)
                put(((oy+y)*N+ox+x)*4,red+l+(181-red)*dust,
                    green+l+(167-green)*dust,blue+l+(144-blue)*dust)
        box=(ox,oy,ox+w-1,oy+h-1)
        for i in range(290 if steel or timber else 150):
            x,y=ox+rand()*w,oy+rand()*h
            dx,dy=rnd(-.7,.7),rnd(-.7,.7)
            if timber: dx,dy=1,.03
            d=rand()**4*(94 if timber else 44)+2
            stroke(x,y,x+dx*d,y+dy*d,rnd(.36,1.12),choice([(42,38,33),(202,184,150)]),rnd(.15,.56),box)
    sc=bpy.context.scene
    im=bpy.data.images.new('Surface bake',width=N,height=N,alpha=False,float_buffer=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(buf)
    im.update()
    sc.view_settings.view_transform='Raw'
    sc.render.image_settings.file_format='JPEG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.image_settings.quality=88
    im.save_render(str(TEX),scene=sc)
    bpy.data.images.remove(im)
    sc.view_settings.view_transform='AgX'
    log('Baked JPEG',TEX.stat().st_size)

# ---- Small construction vocabulary ----------------------------------------------------
O=V((0,0,0))
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
class Batch:
    def __init__(self):
        self.v=[]; self.f=[]; self.look=[]; self.tris=0
    def vert(self,p,ground=False):
        p=V(p)
        if not ground and p.z<G-.004: p.z=G-.004
        self.v.append(p)
        return len(self.v)-1
    def face(self,ids,key,t=1.):
        self.f.append(tuple(ids))
        self.look.append((key,t))
        self.tris+=len(ids)-2
    def quad(self,a,c,d,e,key,t=1.):
        self.face([a,c,d,e],key,t)

def rot(angle=0,roll=0,pitch=0):
    return Euler((roll,pitch,angle),'XYZ').to_matrix()
I=rot()
def local(c,R,p):
    return V(c)+R@V(p)
def bridge(low,high,key,t=1.,open_end=False):
    for i in range(len(low)-int(open_end)):
        j=(i+1)%len(low)
        b.quad(low[i],low[j],high[j],high[i],key,t)
def band(c,R,loop,h):
    return [b.vert(local(c,R,(x,y,h))) for x,y in loop]
def loft(c,R,profiles,key,t=1.,cap=True):
    last=None
    for h,xy in profiles:
        ring=band(c,R,xy,h)
        if last is not None:
            bridge(last,ring,key,t)
        elif cap:
            b.face(ring[::-1],key,t)
        last=ring
    if cap: b.face(ring,key,t)
def rect(w,d):
    return [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]
def chamfer(w,d,e):
    x,y=w/2,d/2
    return [(-x+e,-y),(x-e,-y),(x,-y+e),(x,y-e),(x-e,y),(-x+e,y),(-x,y-e),(-x,-y+e)]
def box(c,dim,key,R=I,t=1.,ch=0):
    w,d,h=dim
    xy=chamfer(w,d,ch) if ch else rect(w,d)
    loft(c,R,[(-h/2,xy),(h/2,xy)],key,t)
def between(p,q):
    dx=V(q)-V(p)
    return (V(p)+V(q))/2,dx.length,dx.to_track_quat('X','Z').to_matrix()
def slat(a,z,w,h,key,t=1.):
    c,l,R=between(a,z)
    box(c,(l,w,h),key,R,t)
def cylinder(p,q,r,key,n=8,t=1.,hollow=0.):
    p,q=V(p),V(q)
    R=(q-p).to_track_quat('Z','Y').to_matrix()
    a=[(r*cos(i*tau/n),r*sin(i*tau/n)) for i in range(n)]
    h=(q-p).length
    if not hollow: loft(p,R,[(0,a),(h,a)],key,t)
    else:
        d=[(x*(1-hollow),y*(1-hollow)) for x,y in a]
        lo,hi=band(p,R,a,0),band(p,R,a,h)
        il,ih=band(p,R,d,0),band(p,R,d,h)
        bridge(lo,hi,key,t); bridge(hi,ih,key,t*1.13)
        bridge(ih,il,'char',t*.71); bridge(il,lo,key,t*1.13)
def rod(path,r,key='oxide',n=4,t=1.):
    """Parallel-transport a thin section around bent reinforcement or cable."""
    path=[V(p) for p in path]
    last=None
    for j,p in enumerate(path):
        f=(path[min(j+1,len(path)-1)]-path[max(0,j-1)]).normalized()
        if last is None: ax=f.orthogonal().normalized()
        by=f.cross(ax).normalized()
        ax=by.cross(f)
        ring=[b.vert(p+r*(ax*cos(i*tau/n)+by*sin(i*tau/n))) for i in range(n)]
        if last is not None: bridge(last,ring,key,t)
        else: b.face(ring[::-1],key,t)
        last=ring
    b.face(last,key,t)
class Frame:
    def __init__(self,c,R):
        self.c=V(c); self.R=R
    def pt(self,x,y,z):
        return local(self.c,self.R,(x,y,z))
    def box(self,p,size,key,r=I,t=1,ch=0):
        box(self.pt(*p),size,key,self.R@r,t,ch)
    def beam(self,a,z,w,h,key,t=1.):
        slat(self.pt(*a),self.pt(*z),w,h,key,t)
    def pipe(self,a,z,r,key='oxide',n=8,t=1.,hollow=0.):
        cylinder(self.pt(*a),self.pt(*z),r,key,n,t,hollow)
    def wire(self,path,r,key='oxide',n=4,t=1.):
        rod([self.pt(*p) for p in path],r,key,n,t)

def chip(c,size,key,R=I,t=1.,bevel=True):
    """A fractured block with independent arrises and a knocked-off top lip."""
    w,d,h=size
    v=min(w,d)
    pts=chamfer(w,d,v*U(.12,.28))
    levels=[]
    for z,k in [(-.5,U(.9,1.02)),(.28 if bevel else .5,1.)]+([(.5,U(.81,.94))] if bevel else []):
        ring=[]
        for x,y in pts:
            ring.append(b.vert(local(c,R,(x*k+v*U(-.064,.064),y*k+v*U(-.064,.064),h*(z+U(-.095,.095))))))
        levels.append(ring)
    b.face(levels[0][::-1],key,t*.84)
    for j,(a,d) in enumerate(zip(levels,levels[1:])):
        bridge(a,d,key,t*(1.08 if j else 1))
    b.face(levels[-1],key,t)
def stone(c,size,key,R=I,t=1.,n=5):
    w,d,h=size
    low=[]; high=[]
    drift=U(-.21,.21)
    for j in range(n):
        a=tau*(j+U(-.21,.21))/n
        x=cos(a)*w*.58; y=sin(a)*d*.58
        low.append(b.vert(local(c,R,(x,y,h*U(-.59,-.29)))))
        high.append(b.vert(local(c,R,(x*U(.35,1.)+drift*w,y*U(.52,1.),h*U(.19,.57)))))
    bridge(low,high,key,t)
    b.face(low[::-1],key,t); b.face(high,key,t)
def grit(x,y,z,s,key,t=1.,n=4):
    a=U(0,tau); h=s*U(.36,.8)
    ax=U(.38,.88)
    v=[b.vert((x+cos(a+i*tau/n)*s*U(.45,.73),y+sin(a+i*tau/n)*s*ax,z)) for i in range(n)]
    top=b.vert((x+s*U(-.21,.21),y+s*U(-.21,.21),z+h))
    for j in range(n): b.face([v[j-1],v[j],top],key,t)
    b.face(v[::-1],key,t)
def girder(c,l,d,R,key='oxide',t=1.):
    # Rolled steel I section with real flange overhangs and recessed web.
    g=Frame(c,R)
    for s in (-1,1):
        g.box((0,0,s*d*.439),(l,d*.88,d*.122),key,t=t)
    g.box((0,0,0),(l,d*.115,d*.80),key,t=t*.77)
def cornice(c,l,R):
    g=Frame(c,R)
    chip(c,(l,.173,.119),'lime',R,.95)
    for z,w,h,k in [(.055,.19,.026,'soot'),(.078,.207,.032,'lime'),(-.055,.185,.021,'lime')]:
        g.box((.004,.008,z),(l+U(-.023,.006),w,h),k,t=1,ch=.015)
def slab(c,l,w,h,R,bars=3):
    g=Frame(c,R)
    chip(c,(l,w,h),'concrete',R)
    for j in range(bars):
        y=w*(j/(max(1,bars-1))-.5)*.65
        x=l*.5
        g.wire([(x-.055,y,0),(x+.048,y,U(-.012,.018)),
                (x+.091,y+U(-.03,.03),U(.025,.09)),(x+U(.093,.16),y+U(-.059,.065),U(.046,.123))],.0053)
def sheet(c,l,w,R,key='zinc',fold=5):
    # Dented, double-sided folded zinc roofing with standing seams
    g=Frame(c,R)
    prev=None
    for i,u in enumerate((-.5,-.12,.27,.5)):
        row=[]
        for j in range(fold*2+1):
            v=j/(fold*2)-.5
            row.append(b.vert(g.pt(l*(u+U(-.035,.035)),w*v,
                        (.012 if j%2==0 else -.006)+(.041,-.012,.004,-.026)[i]+U(-.009,.009))))
        if prev is not None:
            for j in range(1,len(row)):
                b.quad(prev[j-1],row[j-1],row[j],prev[j],key,.89 if j%2 else 1.)
        prev=row
def cable(c,r,R,turns=2):
    g=Frame(c,R)
    path=[]
    for i in range(12*turns+1):
        a=i*tau/12
        k=1+sin(a*3)*.075+i*.009
        path.append((cos(a)*r*k,sin(a)*r*k*.87,.008+i*.00085+sin(a*2)*.003))
    path.extend([(1.2*r,.85*r,.005),(1.55*r,r,.005),(2*r,.6*r,.005)])
    g.wire(path,.0071,'char',4,.77)
def crate(c,R,s=.26,open_top=False):
    g=Frame(c,R)
    g.box((0,0,-.04*s if open_top else 0),(s,.84*s,(.59 if open_top else .75)*s),'oak',t=.63 if open_top else 1)
    for i in (-1,1):
        for j in (-1,1):
            g.box((i*.46*s,j*.43*s,0),(.105*s,.075*s,.79*s),'pine')
        g.box((i*.43*s,0,.393*s),(.14*s,.93*s,.061*s),'pine')
        g.beam((-.41*s,i*.443*s,-.32*s),(.4*s,i*.443*s,.32*s),.024,.015,'pine')
    if open_top:
        g.box((0,0,.258*s),(.8*s,.72*s,.012),'char',t=.55)
        for j in [-1,1]:
            g.box((-.13*s,j*.31*s,.41*s),(.81*s,.17*s,.014),'oak',rot(U(-.21,.21),0,j*.29))
    else:
        g.beam((-.38*s,-.39*s,.406*s),(.38*s,.39*s,.406*s),.028,.014,'pine')
def pallet(c,R,l=.37,w=.30):
    g=Frame(c,R)
    for x in (-.39,0,.39):
        g.box((x*l,0,-.012),(.037,w,.033),'oak',t=.8)
    for j in range(6):
        y=(j-2.5)*w/6
        g.box((U(-.014,.012),y,.012),(l*(.72 if j==1 else 1),w/8,.017),
            'pine' if j%3 else 'oak',rot(U(-.036,.036)),t=U(.82,1.04))
# ---- Fixed paving and equipment --------------------------------------------------------
def paving(n=17):
    rng.seed(921)
    grid=[]
    for j in range(n+1):
        row=[]
        for i in range(n+1):
            x=2.90*(i/n-.5); y=2.90*(j/n-.5)
            if i in (0,n): x+=(-1 if i==0 else 1)*U(-.064,.016)
            else: x+=U(-.034,.034)
            if j in (0,n): y+=(-1 if j==0 else 1)*U(-.063,.016)
            else: y+=U(-.034,.034)
            if i in (0,n) and j in (0,n): x*=.959; y*=.96
            row.append(b.vert((x,y,G+U(-.00081,.00081)),True))
        grid.append(row)
    for j in range(n):
        for i in range(n):
            a,d=grid[j],grid[j+1]
            b.quad(a[i],a[i+1],d[i+1],d[i],'paving')
    edge=grid[0][:-1]+[v[n] for v in grid[:-1]]+grid[n][:0:-1]+[v[0] for v in grid[:0:-1]]
    base=[b.vert((b.v[i].x*.998,b.v[i].y*.998,0),True) for i in edge]
    bridge(base,edge,'tarmac')
    center=b.vert((0,0,0),True)
    for i in range(len(base)): b.face((center,base[i],base[i-1]),'tarmac')

def skip(c,R):
    g=Frame(c,R)
    # Open trapezoidal roll-off skip with a sloping loading end and stiffeners.
    outlines=[]
    for z,w,d,dx in [(0,.466,.294,-.031),(.218,.692,.378,0),
                     (.217,.66,.347,0),(.023,.444,.262,-.03)]:
        outlines.append([b.vert(g.pt(x+dx,y,z)) for x,y in rect(w,d)])
    base,rim,inside,floor=outlines
    b.face(base[::-1],'oxide')
    bridge(base,rim,'olive'); bridge(rim,inside,'oxide')
    bridge(inside,floor,'oxide',.60); b.face(floor,'iron',.55)
    for s in (-1,1):
        g.box((0,s*.188,.215),(.71,.025,.022),'oxide',t=1.15)
        g.box((s*.345,0,.215),(.024,.36,.023),'olive')
        g.box((-.034,s*.144,.024),(.492,.026,.029),'oxide',t=.82)
        for x in (-.225,-.076,.081,.235):
            g.beam((x*.67-.031,s*.15,.027),(x,s*.19,.208),.019,.019,'olive',.94)
        for x in (-.23,.229):
            g.pipe((x,s*.177,.166),(x,s*.217,.166),.014,'iron',6)
    for x in (-.17,.013,.11):
        g.box((x,0,.027),(.022,.261,.012),'oxide',t=.7)
def barrel(x,y,key):
    g=Frame((x,y,G),I)
    g.pipe((0,0,0),(0,0,.176),.061,key,10)
    for z in (.044,.127,.173):
        g.pipe((0,0,z-.005),(0,0,z+.004),.065,'oxide' if z>.15 else key,10,.82)
    g.pipe((.032,0,.174),(.032,0,.183),.012,'iron',6)
def barrier(x,y,ang,l):
    g=Frame((x,y,G),rot(ang))
    a=band(g.c,g.R,rect(l,.13),0)
    b.face(a[::-1],'soot')
    for z,w in [(.031,.13),(.073,.069),(.146,.064),(.158,.049)]:
        d=band(g.c,g.R,rect(l,w),z)
        bridge(a,d,'concrete' if z<.15 else 'lime',.94)
        a=d
    b.face(a,'concrete')
    for s in [-1,1]:
        g.box((l*.33*s,0,.01),(.048,.134,.021),'soot',t=.56)
def equipment():
    skip((-1.005,1.07,G),rot(-.24) @ Matrix.Diagonal((1.,1.,.81)))
    barrier(-1.26,.472,1.41,.477)
    barrier(-.356,1.279,-.106,.439)
    barrel(-.545,1.03,'ochre')
    barrel(-.45,.896,'olive')
    # Fragments left in the gutter even after a final sweep.
    chip((1.18,1.184,.064),(.235,.168,.107),'soot',rot(.22,.085,-.12))
    stone((1.315,1.024,.046),(.121,.167,.071),'lime',rot(-.3))
    stone((-.966,-1.268,.043),(.175,.127,.071),'concrete',rot(.79))

def scrap_car(c,R):
    """Burnt compact with a buckled roof, gutted cabin and empty window openings."""
    g=Frame(c,R)
    # Spaced transverse sections define the crumpled bonnet, sills and tail.
    stations=[(-.39,.123,.047,.115),(-.336,.156,.032,.153),
              (-.223,.166,.031,.14),(.148,.161,.022,.138),
              (.305,.151,.031,.119),(.384,.133,.052,.113)]
    prev=None
    for x,w,bottom,top in stations:
        row=[b.vert(g.pt(x,y,z)) for y,z in [(-w*.89,bottom),(w*.89,bottom),
            (w,top-.027),(w*.91,top),(-w*.91,top+.005),(-w,top-.021)]]
        if prev is None: b.face(row[::-1],'oxide')
        else:
            for i in range(6):
                j=(i+1)%6
                b.quad(prev[i],prev[j],row[j],row[i],'char' if i==3 and x==.148
                       else 'enamel' if i in (2,4) or (i==3 and x>.2) else 'oxide',.94)
        prev=row
    b.face(prev,'oxide',.9)
    for s in (-1,1):
        for x in (-.251,.242):
            g.pipe((x,s*.128,.066),(x,s*.17,.066),.069,'char',10,.76)
            g.pipe((x,s*.17,.066),(x,s*.176,.066),.039,'iron',8)
            g.pipe((x,s*.176,.066),(x,s*.18,.066),.018,'oxide',6)
        g.beam((-.351,s*.15,.121),(.303,s*.147,.113),.013,.016,'iron')
        g.beam((-.218,s*.144,.144),(-.146,s*.119,.226),.035,.021,'enamel')
        g.beam((.149,s*.146,.137),(.055,s*.116,.214),.018,.013,'oxide')
        g.beam((-.068,s*.15,.139),(-.066,s*.119,.211),.017,.012,'iron')
        g.beam((-.165,s*.12,.22),(.075,s*.115,.214),.014,.019,'enamel')
        g.box((-.071,s*.162,.091),(.005,.009,.062),'char')
        g.box((.374,s*.104,.099),(.036,.054,.023),'iron',rot(-s*.21),.94)
        g.box((-.382,s*.09,.094),(.021,.058,.027),'oxide',t=1.12)
        g.box((.281,s*.093,.134),(.161,.008,.007),'oxide',rot(0,0,.135))
    g.box((.385,0,.058),(.029,.304,.025),'iron',rot(.053,.043,0))
    g.box((-.392,0,.054),(.03,.29,.022),'iron')
    g.box((.385,0,.093),(.011,.137,.03),'char')
    for x in (-.135,.066):
        g.box((x,0,.16),(.035,.195,.031),'char')
    # A depressed crown distinguishes the wreck from an intact parked car.
    a=[(-.16,-.12,.223),(.078,-.115,.211),(.067,.116,.22),(-.148,.117,.225)]
    roof=[b.vert(g.pt(*p)) for p in a]
    dent=b.vert(g.pt(-.049,-.025,.188))
    for j in range(4): b.face((roof[j-1],roof[j],dent),'enamel',.95)
    g.beam((.074,-.117,.211),(.068,.112,.218),.015,.015,'oxide')
    g.beam((-.16,-.117,.224),(-.15,.114,.225),.015,.015,'oxide')

# ---- Depletion profiles ---------------------------------------------------------------
gravel=['soot','earth','concrete','lime','ballast','ballast','oxide','iron','brick','tarmac']
def edge_grit(count):
    rng.seed(914)
    # Interrupted strings of grit along the apron, with larger pockets at the corners.
    for i in range(count):
        a=ri(0,3)
        u=U(-1.33,1.33)
        v=1.335-U(0,1)**2*.211
        x,y=[(u,v),(-u,-v),(-v,u),(v,-u)][a]
        s=.012+.038*U(0,1)**2
        grit(x,y,G-.002,s,pick(gravel),U(.69,1.11),pick([3,4,4]))
def radius(x,y):
    return sqrt(x*x+y*y)
def core_height(k,x,y):
    cx,cy,rx,ry,h=[(-.01,.025,.704,.658,.56),(.039,.116,.592,.52,.326),
                    (.093,.118,.42,.337,.138)][k]
    dx=(x-cx)/rx; dy=(y-cy)/ry
    a=atan2(dy,dx)
    r=radius(dx,dy)*(1+.068*sin(3*a+1.21)+.045*sin(7*a-.47)+.035*sin(a*5))
    q=max(0,1-r**1.55)
    if k==1:
        # Truncated working face scooped out from the south-west.
        q*=limit((radius((x+.23)*.95,y+.37)-.42)*7.5)
    if k==2: q*=.96+.09*cos(14*x)
    return G-.003+h*q*(.982+.046*sin(x*17+y*5)+.044*cos(y*21-4*x))
def corner_height(k,x,y):
    cx,cy,rx,ry,h=[(1.069,1.048,.39,.405,.365),(1.109,1.097,.33,.31,.197)][k]
    dx=(x-cx)/rx; dy=(y-cy)/ry
    q=radius(dx,dy)*(1+.08*cos(5*atan2(dy,dx)+.8))
    return G-.001+h*max(0,1-q**1.56)
def mass(k,corner=False):
    rng.seed(515+int(corner))
    if corner:
        cx,cy,rx,ry=[(1.069,1.048,.423,.45),(1.109,1.097,.372,.356)][k]
        elev=corner_height
    else:
        cx,cy,rx,ry=[(-.01,.025,.804,.75),(.039,.116,.682,.59),(.093,.118,.493,.406)][k]
        elev=core_height
    n=14 if corner else 23
    prev=None
    center=b.vert((cx,cy,elev(k,cx,cy)))
    nr=4 if corner else 6
    for j in range(1,nr+1):
        row=[]
        for i in range(n):
            a=tau*(i+U(-.25,.25)+.4*j)/n
            r=j/nr*U(.966,1.053)
            x=min(1.393,cx+cos(a)*r*rx); y=min(1.389,cy+sin(a)*r*ry)
            z=elev(k,x,y)
            if j==nr: z=.0117
            row.append(b.vert((x,y,z)))
        for i in range(n):
            t=U(.76,1.04)
            key=pick(['ballast','ballast','earth','tarmac']) if j>nr*.65 else 'ballast'
            if prev is None: b.face([center,row[i-1],row[i]],key,t)
            else:
                b.face([prev[i-1],row[i-1],row[i]],key,t)
                b.face([prev[i-1],row[i],prev[i]],key,t*.96)
        prev=row

def shoulder(k):
    rng.seed(722)
    if k==0:
        mass(k,True)
        chip((.866,1.192,.14),(.367,.261,.217),'lime',rot(.25,.05,-.2))
        chip((1.225,.894,.131),(.332,.277,.215),'soot',rot(-.19,-.11,.205))
        chip((1.241,1.199,.23),(.318,.282,.245),'concrete',rot(.23,.22,.21))
        slab((.969,.881,.244),.43,.245,.135,rot(2.94,-.13,-.36),2)
        cornice((1.052,1.195,.376),.551,rot(-.22,.14,-.13))
        chip((1.245,1.11,.427),(.233,.225,.201),'lime',rot(.31,.18,.14))
        chip((.927,1.004,.368),(.27,.224,.187),'soot',rot(-.49,.06,.28))
        girder((1.079,.976,.477),.715,.102,rot(.711,.21,-.294),'oxide')
        girder((1.005,.879,.333),.65,.082,rot(.56,-.35,-.33),'iron')
        cornice((.741,1.046,.158),.397,rot(1.657,-.55,-.18))
        stone((1.22,.702,.088),(.246,.186,.162),'lime',rot(.1),.87)
        sheet((1.249,.85,.241),.29,.197,rot(-.91,.22,.41),'oxide',3)
    if k==1:
        mass(k,True)
        chip((.926,1.223,.102),(.315,.231,.175),'lime',rot(.28,.07,-.22))
        chip((1.216,.937,.099),(.314,.245,.148),'soot',rot(-.24,-.018,.18))
        chip((1.208,1.166,.197),(.301,.242,.2),'concrete',rot(.26,.23,.24))
        cornice((1.073,1.034,.219),.39,rot(-.374,.26,-.116))
        girder((1.048,1.096,.266),.62,.078,rot(.923,-.268,-.21),'oxide')
    if k==2:
        chip((1.027,1.212,.072),(.269,.172,.112),'lime',rot(.14,.025,-.082))
        chip((1.201,.919,.068),(.198,.147,.115),'soot',rot(-.41,-.063,.12))
        stone((1.033,1.067,.053),(.205,.154,.094),'concrete',rot(.121))
    for i in range([25,18,6][k]):
        a=U(2,5.93); d=U(.274,.471)*[1,.83,.59][k]
        x=min(1.324,1.073+cos(a)*d); y=min(1.332,1.085+sin(a)*d)
        h=corner_height(k,x,y) if k!=2 else G
        s=U(.058,.157) if k!=2 else U(.045,.082)
        stone((x,y,h+s*.16),(s,s*U(.69,1.08),s*.69),pick(gravel),
              rot(a,U(-.22,.22),U(-.189,.178)),U(.79,1.05),4)

def hero_full():
    # Burnt car along the near slope. Girder and concrete cross the crown.
    scrap_car((-.277,-.203,.33),rot(-.92,.61,.035))
    chip((-.517,-.178,.154),(.27,.166,.172),'soot',rot(-1.31,.26,-.112))
    stone((-.243,-.477,.141),(.235,.185,.177),'ballast',rot(-.43))
    cornice((-.348,.286,.347),.422,rot(.81,-.51,.144))
    slab((.19,-.245,.404),.439,.245,.141,rot(-.972,.283,.491),3)
    chip((.306,.275,.373),(.341,.216,.182),'soot',rot(.642,-.15,.281))
    chip((-.113,.102,.525),(.292,.227,.175),'concrete',rot(.51,.19,-.16))
    girder((.026,.017,.606),.937,.115,rot(.53,.22,-.198),'oxide',.94)
    girder((.088,.098,.564),.791,.079,rot(-.881,.54,.052),'iron')
    sheet((.064,-.113,.55),.369,.24,rot(-.49,.36,.31),'zinc')
    sheet((-.475,.086,.271),.39,.225,rot(1.12,-.83,-.21),'iron',4)
    girder((.397,-.102,.292),.683,.092,rot(-1.14,.13,.409),'oxide')
    crate((.016,.436,.302),rot(.21,-.38,.26),.259,True)
    crate((.475,.112,.210),rot(-.44,.14,.22),.226)
    chip((-.143,.425,.253),(.247,.16,.115),'lime',rot(-.12,-.65,.21))
    chip((.025,-.439,.269),(.246,.21,.161),'soot',rot(.26,.51,-.27))
    for j in range(3):
        p=V((.057+.092*j,-.129+j*.021,.491-.033*j))
        q=V((.187+.094*j,-.529+j*.015,.235-.026*j))
        cylinder(p,q,.051 if j!=1 else .045,'iron' if j!=1 else 'oxide',9,1,.2)
    cable((-.245,.211,.48),.112,rot(1.81,-.38,-.1),2)
    box((.167,.414,.30),(.46,.059,.047),'pine',rot(1.76,.212,.67))
    box((-.512,.098,.296),(.426,.048,.046),'oak',rot(.87,-.3,-.45))
def hero_worked():
    slab((.216,.086,.286),.412,.208,.115,rot(-1.126,-.16,.278),3)
    girder((.049,.214,.331),.725,.101,rot(.493,.23,.09),'oxide',.95)
    chip((-.192,.244,.235),(.218,.19,.147),'soot',rot(-.26,.14,.046))
    chip((.062,.379,.203),(.24,.208,.113),'lime',rot(1.39,-.14,.467))
    crate((.438,.124,.146),rot(-.54,.18,.193),.214,True)
    sheet((-.276,.099,.166),.367,.254,rot(1.54,-.56,-.29),'zinc')
    cylinder((.157,.271,.287),(.397,-.154,.15),.05,'iron',9,1,.24)
    cylinder((.256,.267,.281),(.476,-.138,.121),.038,'oxide',8,1,.22)
    box((-.323,.335,.146),(.34,.046,.038),'oak',rot(.87,-.32,-.115))
    box((.051,.357,.203),(.435,.054,.037),'pine',rot(.88,-.315,.373))
    cable((.032,.076,.314),.094,rot(-.68,.461,-.123))
def hero_remnant():
    girder((.107,.159,.149),.373,.061,rot(.37,.062,-.086),'oxide')
    stone((-.082,.149,.1),(.175,.112,.105),'concrete',rot(1.079))
    cylinder((.209,.198,.124),(.303,-.018,.072),.032,'iron',8,1,.22)
    box((.03,.031,.105),(.309,.036,.022),'oak',rot(-.88,.1,.165))
    sheet((.31,.188,.104),.176,.109,rot(-1.361,.28,-.14),'iron',3)

def fragments(k):
    # Fracture rubble on the slopes, biased towards dark iron and soot.
    rng.seed(732)
    for j in range([89,68,55][k]):
        a=U(0,tau); d=U(.24,.71)*[1,.84,.564][k]
        x,y=d*cos(a),d*sin(a)+[.02,.095,.109][k]
        h=core_height(k,x,y)
        if k==1 and h<.053 and y<.07: continue
        if k==0 and abs(x*.794+y*.606+.37)<.206 and abs(y*.794-x*.606)<.418: continue
        s=U(.075,.221)*[1,.873,.522][k]
        key=pick(['soot','ballast','iron','oxide','char','brick','tarmac','concrete','iron','lime'])
        R=rot(a+U(-1,1),U(-.61,.51),U(-.31,.916))
        pos=(x,y,h+s*.061)
        if key=='iron' and j%2:
            box(pos,(s*1.31,s*.42,s*.43),key,R,U(.62,1.09))
        elif j%8==3:
            chip(pos,(s,s*.87,s*.68),key,R,U(.71,1.04),False)
        else:
            stone(pos,(s,s*U(.62,1.01),s*U(.54,.84)),key,R,U(.63,1.05),ri(4,6))
def overflow(k):
    if k==0:
        pallet((-.846,-.416,.045),rot(.52,.054,-.037))
        box((-.844,-.363,.086),(.327,.055,.035),'oak',rot(-.28,.02,.077))
        crate((-.816,.337,.094),rot(.24,-.052,.088),.193,True)
        girder((.667,-.556,.064),.562,.085,rot(.387,-.24,-.03),'iron')
        box((.658,-.632,.051),(.474,.074,.043),'pine',rot(.175,-.17,-.079))
        chip((-.316,-.716,.063),(.227,.135,.103),'soot',rot(.516,.143,.122))
        sheet((.815,.165,.084),.397,.319,rot(.84,.015,.129),'zinc')
        sheet((.778,.164,.079),.412,.278,rot(.621,.041,.114),'oxide',4)
        slab((.212,.777,.091),.369,.219,.144,rot(2.863,.036,-.044),2)
        cylinder((-.771,.019,.069),(-.508,.358,.107),.053,'oxide',8,1,.19)
    if k<2:
        pallet((.894,-.744,.046),rot(-.45,.034,-.041),.34,.286)
        cable((-.81,-.061,.019),.126,rot(-.97))
        girder((-.394,.632,.06),.388,.068,rot(.483,-.09,-.039),'oxide',.88)
        box((-.674,.496,.044),(.331,.071,.042),'pine',rot(-.51,-.11,.046))
        cylinder((.927,-.22,.056),(1.183,-.418,.055),.042,'iron',9,.94,.23)
        cylinder((.972,-.163,.047),(1.257,-.396,.047),.034,'oxide',8,.93,.21)
    if k==1:
        girder((.636,-.373,.063),.477,.077,rot(.396,.19,.092),'iron')
        sheet((.798,.245,.059),.332,.21,rot(.783,.043,.054),'oxide',4)
        pallet((-.807,-.431,.046),rot(.33,.033,.045))
    if k==2:
        box((.594,.383,.029),(.237,.039,.023),'oak',rot(.37))
        box((-.455,.282,.028),(.168,.042,.021),'iron',rot(-.342))
    # Bricks, spalls and broken stone lie in groups where loads have slumped.
    rng.seed(1532)
    for j in range([56,39,21][k]):
        a=U(0,tau)
        d=U(.595,.948)*[1,.9,.64][k]
        x,y=cos(a)*d,sin(a)*d+.064
        if k>0 and y<0 and -.448<x<.11: continue
        s=U(.055,.153)*[1,.9,.7][k]
        if j%5==0:
            box((x,y,G+s*.18),(s,.56*s,.396*s),'brick',rot(a,U(-.18,.18),U(-.15,.15)),U(.72,1.03))
        else:
            stone((x,y,G+s*.18),(s,s*.773,s*.614),pick(gravel),
                rot(a,U(-.21,.21),U(-.26,.26)),U(.7,1.1),4)
    for x,y,n in [(.611,.445,9),(-.947,-.641,6),(.31,-.802,8),(-.633,.515,7),(1.151,.592,6)]:
        for j in range([n,n//2,n//4][k]):
            dx,dy=U(-.128,.13),U(-.085,.09)
            box((x+dx,y+dy,.033+.029*(j%4==2)),(U(.071,.103),.051,.036),
                pick(['brick','brick','soot']),rot(U(0,tau),U(-.28,.22),U(-.34,.31)),U(.75,1.14))

def spill(k,target):
    # Pick additional gravel within the remaining budget, keeping the bite open.
    rng.seed(9471)
    hubs=[(-.97,-.619),(.344,-.79),(.711,.473),(-.681,.53),(1.121,.607),
          (.864,-.616),(-.285,-.521),(-.392,.612),(.608,.081),(-1.196,.884)]
    while b.tris<target-5:
        if k==3:
            a=ri(0,3); u=U(-1.33,1.33); v=U(1.15,1.346) if U(0,1)<.85 else U(.84,1.29)
            x,y=[(u,v),(-u,-v),(-v,u),(v,-u)][a]
            grit(x,y,G-.002,U(.009,.031),pick(gravel),U(.65,1.1))
            continue
        if U(0,1)<.53:
            a=U(0,tau)
            d=U(.261,1.14)*[1,.854,.519][k]
            x=cos(a)*d; y=sin(a)*d+.092
        else:
            x,y=pick(hubs)
            x+=rng.gauss(0,.125); y+=rng.gauss(0,.131)
        if max(abs(x),abs(y))>1.334: continue
        if k>0 and y<.014 and -.536<x<.14 and U(0,1)<.84: continue
        shrink=.936 if k==0 else 1.
        z=max(G-.002,core_height(k,x/shrink,y/shrink)-.003)
        s=(.016+.065*U(0,1)**2)*[1,.924,.77][k]
        grit(x,y,z,s,pick(gravel),U(.61,1.07),ri(3,5))
def settle(batch):
    """Drop disconnected islands onto the nearest supporting surface.
    Connected faces and intersecting pieces move as a unit. The second
    pass catches pieces that landed on a fragment that was itself loose.
    """
    faces,points=batch.f,batch.v
    anchored=G+.0009
    for step in range(3):
        parent=list(range(len(points)))
        def origin(i):
            while parent[i]!=i:
                parent[i]=parent[parent[i]]
                i=parent[i]
            return i
        def unite(i,j):
            a,d=origin(i),origin(j)
            if a!=d: parent[max(a,d)]=min(a,d)
        for face in faces:
            for i in face[1:]: unite(face[0],i)
        tree=BVHTree.FromPolygons(points,faces)
        for i,j in tree.overlap(tree):
            if i<j: unite(faces[i][0],faces[j][0])
        groups={}
        for i in range(len(points)):
            groups.setdefault(origin(i),[]).append(i)
        moved=0
        for root,ids in groups.items():
            gap=min(points[i].z for i in ids)-G
            if gap+G<=anchored: continue
            for i in ids:
                result=tree.ray_cast(points[i]-Z*.00018,-Z,gap+.001)
                if result[2] is not None and origin(faces[result[2]][0])!=root:
                    gap=min(gap,result[3]+.00018)
                if gap<.00095: break
            if gap>=.00095:
                moved+=1
                for i in ids: points[i].z-=gap+.00051
        if not moved: break
        log('Settle pass',step+1,'placed',moved,'loose pieces')

def layout(k):
    global b
    b=Batch()
    paving()
    equipment()
    edge_grit(186)
    stats=[b.tris]
    if k<3:
        shoulder(k); stats.append(b.tris)
        first=len(b.v)
        mass(k); fragments(k); stats.append(b.tris)
        (hero_full,hero_worked,hero_remnant)[k](); stats.append(b.tris)
        if k==0:
            # Pull the tall pieces inside the working radius as one rigid layout.
            for v in b.v[first:]:
                v.x*=.936
                v.y*=.936
        overflow(k); stats.append(b.tris)
    spill(k,[11700,9360,6320,4260][k])
    settle(b)
    log(STAGES[k],'running triangles',stats,'total',b.tris,'extents',
        [(round(min(p[i] for p in b.v),4),round(max(p[i] for p in b.v),4)) for i in range(3)])
    log('highest in ring',max(p.z for p in b.v if .66<radius(p.x,p.y)<1.26 and min(p.xy)<.55))
    return b
# ---- Surface bake and mesh assembly ---------------------------------------------------
def setup_materials():
    atlas=bpy.data.images.load(str(TEX),check_existing=False)
    atlas.name='Salvage surfaces'
    atlas.pack()
    mats=[]
    for name,metal,rough in [('Debris',0.,.89),('Scrap',.39,.817),('Paving',0.,.925)]:
        m=bpy.data.materials.new(name)
        m.use_backface_culling=False
        m.roughness=rough
        m.metallic=metal
        nodes=m.node_tree.nodes
        connect=m.node_tree.links.new
        p=nodes.get('Principled BSDF')
        p.inputs['Metallic'].default_value=metal
        p.inputs['Roughness'].default_value=rough
        im=nodes.new('ShaderNodeTexImage'); im.image=atlas; im.location=(-880,302)
        vc=nodes.new('ShaderNodeVertexColor'); vc.layer_name='Exposure'; vc.location=(-780,-11)
        mul=nodes.new('ShaderNodeMixRGB'); mul.blend_type='MULTIPLY'; mul.location=(-366,204)
        mul.inputs[0].default_value=1.
        connect(im.outputs['Color'],mul.inputs[1])
        connect(vc.outputs['Color'],mul.inputs[2])
        connect(mul.outputs[0],p.inputs['Base Color'])
        mats.append(m)
    return mats

def empty(name,parent=None):
    o=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(o)
    o.empty_display_size=.18
    o.parent=parent
    return o

def hemisphere(n):
    rays=[]
    for j in range(n):
        a=j*2.3999632297
        r=sqrt((j+.5)/n)
        rays.append(V((cos(a)*r,sin(a)*r,sqrt(1-r*r))))
    return rays
samples=hemisphere(14); floor_samples=hemisphere(42)

def generate_stage(k,mats,parent):
    batch=layout(k)
    name=STAGES[k]+'_Surface'
    me=bpy.data.meshes.new(name)
    me.from_pydata(batch.v,[],batch.f)
    me.update()
    for m in mats: me.materials.append(m)
    me.uv_layers.new(name='Atlas')
    exposure=me.color_attributes.new(name='Exposure',type='BYTE_COLOR',domain='CORNER')
    me.color_attributes.active_color=exposure
    tree=BVHTree.FromPolygons(batch.v,batch.f,all_triangles=False,epsilon=0.)
    uv_data=array('f')
    colour_data=array('f')
    ids=array('i')
    rng.seed(8721)
    pad_cache={}
    for p,(key,t) in zip(me.polygons,batch.look):
        is_pad=key=='paving'
        ids.append(2 if is_pad else int(key in ('iron','zinc')))
        nor=p.normal.copy()
        if nor.length<.01: nor=Z.copy()
        vs=[batch.v[i] for i in p.vertices]
        mid=sum(vs,V((0,0,0)))/len(vs)
        if is_pad:
            for v in vs:
                uv_data.extend(((.5+v.x/3)*PAD/N,(.5+v.y/3)*PAD/N))
        else:
            if nor.z>.48 and key+'_d' in patches: key+='_d'
            x,y,w,h=patches[key]
            # Orient longest edge to follow the stock, timber and steel direction.
            a=max((vs[j]-vs[j-1] for j in range(len(vs))),key=lambda d:d.length_squared).normalized()
            d=nor.cross(a).normalized()
            xy=[((v-mid).dot(a),(v-mid).dot(d)) for v in vs]
            sx,sy=zip(*xy)
            dx=max(sx)-min(sx); dy=max(sy)-min(sy)
            scale=min(U(455,601),(w-16)/(dx+.001),(h-16)/(dy+.001))
            ox=x+U(7,w-7-dx*scale)-min(sx)*scale
            oy=y+U(7,h-7-dy*scale)-min(sy)*scale
            for u,v in xy: uv_data.extend(((ox+u*scale)/N,(oy+v*scale)/N))
        # Bake short-range occlusion at each face corner. No key light is baked,
        # so rotated game pieces respond consistently to the map's sun.
        mat=nor.to_track_quat('Z','Y').to_matrix()
        dirs=[mat@v for v in (floor_samples if is_pad else samples)]
        for vid,v in zip(p.vertices,vs):
            if is_pad and vid in pad_cache:
                colour_data.extend(pad_cache[vid]); continue
            start=v.lerp(mid,.014 if is_pad else .084)+nor*.00145
            hit=0.
            for ray in dirs:
                dist=tree.ray_cast(start,ray,.239)[3]
                if dist is not None:
                    hit+=1/(1+dist*10)
            occ=limit(hit/len(dirs))
            value=limit((1.-occ*.84)**1.52 * t**1.45 * (.89+.11*max(nor.z,0) if not is_pad else 1.),.105,1.)
            rgb=(value,value,value*.992,1.)
            if is_pad: pad_cache[vid]=rgb
            colour_data.extend(rgb)
    me.uv_layers['Atlas'].uv.foreach_set('vector',uv_data)
    exposure.data.foreach_set('color',colour_data)
    me.polygons.foreach_set('material_index',ids)
    me.update()
    ob=bpy.data.objects.new(name,me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent=parent
    return ob

def read_glb():
    with GLB.open('rb') as f:
        magic,version,total=struct.unpack('<4sII',f.read(12))
        assert magic==b'glTF' and version==2 and total==GLB.stat().st_size
        n,kind=struct.unpack('<I4s',f.read(8))
        assert kind==b'JSON'
        doc=json.loads(f.read(n))
        nb,t=struct.unpack('<I4s',f.read(8))
        assert t==b'BIN\0'
        payload=f.read(nb)
    return doc,payload

def export_all():
    bpy.context.view_layer.update()
    status=bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',
        export_yup=True,export_apply=True,export_animations=False,
        export_lights=False,export_cameras=False,export_materials='EXPORT',
        export_keep_originals=False,export_image_format='JPEG',
        export_jpeg_quality=88,export_image_quality=88,
        export_normals=True,export_texcoords=True,export_vertex_color='ACTIVE',
        export_all_vertex_colors=False,export_active_vertex_color_when_no_material=True,
        use_visible=False,check_existing=False)
    assert 'FINISHED' in status
    doc,_=read_glb()
    log('GLB bytes',GLB.stat().st_size,'images',doc.get('images'))
    log('PBR',[(m['name'],m.get('pbrMetallicRoughness')) for m in doc.get('materials',[])])
    log('GLB attributes',doc['meshes'][0]['primitives'][0]['attributes'])
def build(quick=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not (quick and TEX.exists()):
        bake_atlas()
    mats=setup_materials()
    root=empty('SalvageDump')
    stages=[]
    for j,key in enumerate(STAGES):
        stage=empty(key,root)
        generate_stage(j,mats,stage)
        stages.append(stage)
    export_all()
    return stages

# ---- Render-only setup ----------------------------------------------------------------
def stage_import():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    status=bpy.ops.import_scene.gltf(filepath=str(GLB))
    assert 'FINISHED' in status
    bpy.context.view_layer.update()
    return [bpy.data.objects[key] for key in STAGES]

def display_paving():
    # Preview surround. Same scale for every pad, broad quiet slabs.
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.001))
    ground=bpy.context.object
    ground.name='Preview paving'
    m=bpy.data.materials.new('Surround')
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    p=nodes['Principled BSDF']
    p.inputs['Roughness'].default_value=.94
    coords=nodes.new('ShaderNodeTexCoord')
    fine=nodes.new('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value=89
    fine.inputs['Detail'].default_value=3
    link(coords.outputs['Object'],fine.inputs['Vector'])
    grain=nodes.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value=3.36
    grain.inputs['Detail'].default_value=8
    grain.inputs['Roughness'].default_value=.69
    link(coords.outputs['Object'],grain.inputs['Vector'])
    tile=nodes.new('ShaderNodeTexBrick')
    tile.inputs['Scale'].default_value=1.
    tile.inputs['Brick Width'].default_value=.665
    tile.inputs['Row Height'].default_value=.39
    tile.inputs['Mortar Size'].default_value=.0024
    tile.inputs['Mortar Smooth'].default_value=.84
    tile.inputs['Color1'].default_value=(.512,.468,.391,1)
    tile.inputs['Color2'].default_value=(.568,.525,.454,1)
    tile.inputs['Mortar'].default_value=(.358,.326,.286,1)
    link(coords.outputs['Object'],tile.inputs['Vector'])
    base=tile.outputs['Color']
    for no,w in [(fine,.32),(grain,.284)]:
        mix=nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=w
        link(base,mix.inputs[1]); link(no.outputs['Fac'],mix.inputs[2])
        base=mix.outputs[0]
    link(base,p.inputs['Base Color'])
    ground.data.materials.append(m)

def preview(stages,draft=False):
    sc=bpy.context.scene
    yaw=radians(11)
    step=3.56
    for j,e in enumerate(stages):
        e.location=((j-1.5)*step+.84,0,0)
        e.rotation_euler.z=yaw
    display_paving()
    bpy.ops.mesh.primitive_cube_add(size=1,location=(stages[0].location.x-2.53,-.15,.425))
    truck=bpy.context.object
    truck.name='Preview truck envelope'
    truck.dimensions=(2.1,.95,.85)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    truck.rotation_euler.z=yaw+pi*.5
    bevel=truck.modifiers.new('Small edge bevel','BEVEL'); bevel.width=.014; bevel.segments=3
    m=bpy.data.materials.new('Scale box')
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.386,.325,.227,1)
    m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.91
    truck.data.materials.append(m)
    world=bpy.data.worlds.new('Noon sky'); sc.world=world
    world.node_tree.nodes['Background'].inputs[0].default_value=(.827,.887,1,1)
    world.node_tree.nodes['Background'].inputs[1].default_value=.58
    bpy.ops.object.light_add(type='SUN',location=(-6,-4,10))
    sun=bpy.context.object
    sun.rotation_euler=(V((0,0,0))-sun.location).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.75
    sun.data.color=(1.,.944,.825)
    sun.data.angle=radians(1.35)
    f=radians(50)
    aim=V((0,0,.078))
    bpy.ops.object.camera_add(location=aim+V((0,-cos(f),sin(f)))*22)
    cam=bpy.context.object
    cam.rotation_euler=(aim-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO'; cam.data.ortho_scale=16.48
    sc.camera=cam
    sc.render.engine='CYCLES'
    sc.cycles.samples=5 if draft else 24
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=3
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=1
    sc.cycles.sample_clamp_indirect=4
    sc.render.resolution_x=2460 if draft else 4920
    sc.render.resolution_y=564 if draft else 1128
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.filepath=str(PNG)
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.36
    bpy.ops.render.render(write_still=True)
    for e in stages:
        e.location=(0,0,0); e.rotation_euler=(0,0,0)

# ---- Inspection of the binary and its Blender round trip ------------------------------
def share_texture():
    """Coalesce repeated glTF texture descriptors for the same image and sampler."""
    doc,data=read_glb()
    textures=doc['textures']
    if len(textures)==1: return
    assert len(doc['images'])==1 and all(t==textures[0] for t in textures)
    doc['textures']=textures[:1]
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    j=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode('utf-8')
    j+=b' '*((-len(j))%4)
    GLB.write_bytes(struct.pack('<4sIII4s',b'glTF',2,len(j)+len(data)+28,len(j),b'JSON')+
                    j+struct.pack('<I4s',len(data),b'BIN\0')+data)

def dims(points):
    return tuple((min(row),max(row)) for row in zip(*points))

def inspect(stages):
    doc,data=read_glb()
    size=GLB.stat().st_size
    log('Inspecting',GLB.name,format(size,','),'bytes')
    assert 0<size<5_000_000
    assert not doc.get('animations') and not doc.get('cameras')
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert all('uri' not in b for b in doc['buffers'])
    assert len(doc['images'])==1 and len(doc['textures'])==1
    for image in doc['images']:
        log('image',image,'uri present', 'uri' in image)
        assert 'uri' not in image and 'bufferView' in image
        view=doc['bufferViews'][image['bufferView']]
        start=view.get('byteOffset',0)
        jpeg=data[start:start+view['byteLength']]
        assert jpeg[:2]==b'\xff\xd8' and image['mimeType']=='image/jpeg'
        sof=jpeg.find(b'\xff\xc0')
        if sof<0: sof=jpeg.index(b'\xff\xc2')
        assert struct.unpack_from('>HH',jpeg,sof+5)==(N,N)
        log('JPEG',N,'x',N,len(jpeg),'bytes')
    assert len(doc['materials'])<=6
    descriptions=[]
    for m in doc['materials']:
        f=m['pbrMetallicRoughness']
        log('material',m['name'],f)
        assert .75<=f['roughnessFactor']<=.95 and f['baseColorTexture']['index']==0
        assert max(m.get('emissiveFactor',[0,0,0]))==0 and 'emissiveTexture' not in m
        descriptions.append('| `%s` | %.3f | %.2f |'%(m['name'],f['roughnessFactor'],f['metallicFactor']))
    nodes=doc['nodes']
    assert len(nodes)==9 and len(doc['meshes'])==4
    for node in nodes:
        assert not any(k in node for k in ('camera','skin','matrix'))
        assert node.get('translation',[0,0,0])==[0,0,0] and node.get('scale',[1,1,1])==[1,1,1]
        assert node.get('rotation',[0,0,0,1])==[0,0,0,1]
    root=bpy.data.objects['SalvageDump']
    assert not root.parent and root.type=='EMPTY' and set(root.children)==set(stages)
    assert len(bpy.context.scene.objects)==9
    for o in sorted(bpy.context.scene.objects,key=lambda ob:ob.name):
        log(o.name, o.type, 'parent',o.parent.name if o.parent else '-')
        assert all(abs(o.matrix_world[i][j]-int(i==j))<1e-6 for i in range(4) for j in range(4))
    summary=[]
    total=0
    allpoints=[]
    for i,stage in enumerate(stages):
        assert stage.type=='EMPTY' and stage.parent==root and len(stage.children)==1
        ob=stage.children[0]
        assert ob.type=='MESH' and ob.name==stage.name+'_Surface'
        me=ob.data
        me.calc_loop_triangles()
        tri=len(me.loop_triangles)
        total+=tri
        pts=[ob.matrix_world@v.co for v in me.vertices]
        allpoints.extend(pts)
        (x0,x1),(y0,y1),(z0,z1)=dims(pts)
        mh=max(p.z for p in pts if p.x**2+p.y**2<.6**2)
        log(stage.name,format(tri,','),'triangles | Blender XYZ',dims(pts),
                '| glTF XYZ',((x0,x1),(z0,z1),(-y1,-y0)),'| central peak',round(mh,4))
        assert max(abs(x0),abs(x1),abs(y0),abs(y1))<=1.501 and abs(z0)<.0001
        assert 2.83<x1-x0<3.001 and 2.83<y1-y0<3.001
        assert [( .58<=mh<=.91),(.34<=mh<=.482),(.14<=mh<=.242),(mh<=.04)][i]
        assert 4000<=tri<=12000
        nd=next(n for n in nodes if n['name']==ob.name)
        actual=0
        for prim in doc['meshes'][nd['mesh']]['primitives']:
            assert prim.get('mode',4)==4
            assert {'NORMAL','POSITION','TEXCOORD_0','COLOR_0'}<=set(prim['attributes'])
            actual+=doc['accessors'][prim['indices']]['count']//3
        assert actual==tri
        summary.append('| `%s` | `%s` | %s | %.3f × %.3f × %.3f | %.3f |'%(
            stage.name,ob.name,format(tri,','),x1-x0,y1-y0,z1-z0,mh))
    log('Total',format(total,','),'triangles. Blender XYZ bounds',dims(allpoints))
    (x0,x1),(y0,y1),(z0,z1)=dims(allpoints)
    assert 16000<=total<=48000
    notes=f"""# Salvage Dump

One original city salvage node for the Paris map. `salvage_dump.glb` contains **{total:,} triangles** and occupies **{size:,} bytes** ({size/1e6:.3f} MB).

## Switching stages

The sole root is the empty `SalvageDump`. Its four children are empties at the ground origin. Each contains one complete mesh. Show exactly one child at a time. All four overlap on import, with identity transforms and no visibility controls or animations.

| Stage | Mesh | Triangles | Width × depth × height in tiles | Centre peak |
|---|---|---:|---:|---:|
{chr(10).join(summary)}

The glTF bounds in tiles are X [{x0:.4f}, {x1:.4f}], Y [{z0:.4f}, {z1:.4f}] and Z [{-y1:.4f}, {-y0:.4f}]. Positive Y is up. The centre peak measures the inner 0.6 tiles. The retained skip sets the overall height after the last load. The paving is about 0.015 tiles thick.

## Surfaces

| Material | Roughness | Metallic |
|---|---:|---:|
{chr(10).join(descriptions)}

One shared 2048 × 2048 base-colour JPEG at quality 88 occupies {len(jpeg):,} bytes in buffer view {image['bufferView']}. It has no URI. The software bake includes the paving, oil, tyre marks, scratches, dust, soot, stone, zinc, iron, rust and wood. Faces reuse atlas regions for the same stock. Each state has its own contact shading in `COLOR_0`, multiplied into the atlas. Preserve vertex colours in the game material. Roughness is constant per material. No emission or external assets.

## Reproduction and checks

Run these commands from this folder in order. The second invocation checks the binary in a fresh Blender session.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_salvage_dump.py
/opt/homebrew/bin/blender -b --factory-startup --python build_salvage_dump.py -- --inspect
```

The script checks the GLB hierarchy, transforms, image storage, material channels, file size and triangle counts against the re-imported meshes. The 50° preview uses the imported meshes under a noon sun. The surround, lighting, camera, spacing and 2.1 × 0.95 × 0.85 truck envelope exist only for the render.

## Scope

The optional roughness image is omitted. The model was checked in Blender. Truck movement, stage switching and final map lighting have not been tested in the game.
"""
    (HERE/'NOTES.md').write_text(notes,encoding='utf-8')
    log('Inspection passed. NOTES.md written.')

if __name__=='__main__':
    opts=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--inspect' in opts:
        inspect(stage_import())
    else:
        build('--reuse-bake' in opts)
        share_texture()
        states=stage_import()
        inspect(states)
        if '--no-render' not in opts:
            preview(states,'--draft' in opts)
        if '--reuse-bake' not in opts:
            TEX.unlink(missing_ok=True)
