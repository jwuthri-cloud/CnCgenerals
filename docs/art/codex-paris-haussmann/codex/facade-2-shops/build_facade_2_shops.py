"""Paris double boutique. Run with Blender 5.3.1 --background --factory-startup.
All coordinates in the builder use (x, depth from street edge, height).
"""
import bpy
import math
import sys
import os
import json
import struct
import subprocess
import random
from mathutils import Vector
from math import floor, exp, sin, cos, pi, hypot
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
OUTPUT = HERE / "facade-2-shops.glb"
NOTES = HERE / "NOTES.md"
NAME = "Paris_Facade2Shops"
BAYS = [-.75, -.25, .25, .75]
LEVELS = [(.50,.75), (.84,1.07), (1.17,1.38), (1.48,1.66)]
EAVES = [(.080,1.800), (.055,1.800), (.048,1.811), (.048,1.825),
         (.028,1.836), (.028,1.850), (.011,1.865), (.000,1.868),
         (.000,1.900), (.080,1.900)]
MANSARD = [(.08,1.9),(.20,2.36),(.38,2.50),(2,2.50)]
COLORS = ['Stone','Zinc','Iron','Dark','Trim']
N = 1024
tiles = {}
rng = random.Random(58721)
field = [rng.random()*2-1 for i in range(65536)]

def clamp(x):
    return 0 if x<0 else 1 if x>1 else x

def noise(x,y):
    a, b = floor(x), floor(y)
    i = (a+b*256) & 65535
    u, v = x-a,y-b
    u *= u*(3-2*u)
    v *= v*(3-2*v)
    return (field[i]*(1-u)+field[(i+1)&65535]*u)*(1-v)+(field[(i+256)&65535]*(1-u)+field[(i+257)&65535]*u)*v

def tint(c,t):
    return (c[0]+t,c[1]+t,c[2]+t)
def dim(c,f):
    return (c[0]*f,c[1]*f,c[2]*f)
def mix(c,d,f):
    f=clamp(f)
    return (c[0]+(d[0]-c[0])*f,c[1]+(d[1]-c[1])*f,c[2]+(d[2]-c[2])*f)
def joint(a):
    return abs(a-floor(a+.5))
def grain():
    return rng.uniform(-1,1)

# Atlas islands have extruded borders for filtering. The painter works in sRGB.
class Canvas:
    def __init__(self, name, x,y,w,h, pad=4):
        self.x, self.y, self.w, self.h, self.pad = x+pad,y+pad,w-pad*2,h-pad*2,pad
        tiles[name]=self
        self.p=[(55,56,52)]*(self.w*self.h)
    def fill(self,f):
        self.p=[f((i+.5)/self.w,(j+.5)/self.h) for j in range(self.h) for i in range(self.w)]
        return self
    def paint(self,i,j,c,a):
        if 0<=i<self.w and 0<=j<self.h:
            n=i+j*self.w
            self.p[n]=mix(self.p[n],c,a)
    def box(self,x,y,X,Y,col,a=1):
        for j in range(round(y*self.h),round(Y*self.h)):
            for i in range(round(x*self.w),round(X*self.w)):
                self.paint(i,j,col,a)
    def path(self,points,c,r=1,a=1):
        # line widths in atlas texels, points in normalised island coordinates
        for (x,y),(X,Y) in zip(points,points[1:]):
            dx,dy=(X-x)*self.w,(Y-y)*self.h
            x,y=x*self.w,y*self.h
            rr=r*.5+.5
            length=max(1e-10,dx**2+dy**2)
            for j in range(max(0,floor(min(y,y+dy)-rr)),min(self.h,1+int(max(y,y+dy)+rr))):
                for i in range(max(0,floor(min(x,x+dx)-rr)),min(self.w,1+int(max(x,x+dx)+rr))):
                    u,v=i+.5-x,j+.5-y
                    f=clamp((dx*u+dy*v)/length)
                    k=rr-hypot(u-dx*f,v-dy*f)
                    if k>0: self.paint(i,j,c,min(k,1)*a)
    def poly(self,pts,c,a=1):
        verts=[(x*self.w,y*self.h) for x,y in pts]
        for j in range(self.h):
            y=j+.5
            q=sorted(x+(X-x)*(y-z)/(Z-z) for (x,z),(X,Z) in zip(verts,verts[1:]+verts[:1]) if (z<=y<Z or Z<=y<z))
            for x,X in zip(q[::2],q[1::2]):
                for i in range(round(x),round(X)): self.paint(i,j,c,a)
    def deposit(self,pixels):
        for j in range(-self.pad,self.h+self.pad):
            k=(self.x-self.pad+(self.y+j)*N)*4
            idx=max(0,min(self.h-1,j))*self.w
            for i in range(-self.pad,self.w+self.pad):
                c=self.p[idx+max(0,min(self.w-1,i))]
                pixels[k]=clamp(c[0]/255)
                pixels[k+1]=clamp(c[1]/255)
                pixels[k+2]=clamp(c[2]/255)
                k+=4

def ashlar(u,v,side=False):
    x,z=2*u,v*(2.5 if side else 1.90)
    b=(x%.50)-.25
    w=abs(b)
    ground=clamp(1-z/.33)
    dirt=noise(x*5,z*3+56)*8+noise(x*20,z*16)*4+noise(x*66,z*62)*3+grain()*3
    rain=noise(86*x,3*z+15)*.57+noise(29*x,6*z+4)*.78+noise(176*x,4*z+18)*.24
    shade=.973-.30*ground-.11*ground*rain-.055*exp(-z*6)
    shade-=.08*exp(-min(x,2-x)*55)
    if side:
        head=1.9+.46*clamp((x-.08)/.12)+.14*clamp((x-.20)/.18)
        shade-=.16*exp(-max(0,head-z)*8)*(.95+rain*.75)
        shade-=.06*max(0,rain-.35)
        shade-=.08*exp(-min(x,2-x)*8)
        dirt+=noise(u*5,v*5)*4
    else:
        shade-=.12*exp(-abs(min(x,2-x)-.04)*95)
        for h in (.44,.77,1.41,1.715,1.80):
            t=h-z
            if 0<=t<.32:
                shade-=(.20*exp(-t*32)+.114*exp(-t*8))*(1.0+rain*.80)
        # Irregular soot blooms on the stone where the glass has been lost.
        for a,h in [(.76,1.4),(1.74,.744),(1.3,1.072)]:
            if abs(a-x)<.29 and abs(h-z)<.27:
                soot=1-hypot((x-a)/.234,(z-h)/.17)+.11*rain+.16*noise(37*x,27*z)
                shade-=.36*clamp(soot)
        for l,h in LEVELS:
            if l-.19<z<h+.115 and w<.19:
                delta=max(w-.125,l-.025-z,z-h-.025,0)
                shade-=.23*exp(-delta*65)
                if z<l-.022:
                    shade-=exp((z-l+.022)*16)*(.09+rain*.10+.17*exp(-abs(w-.115)*90))*clamp((.17-w)*25)
                if z>h+.023:
                    shade-=.16*exp((h+.023-z)*21)*clamp((.16-w)*28)*(1+rain*.66)
        if z<.44:
            shade-=.15*exp(-abs(abs(x%1-.5)-.43)*60)
    # Narrow horizontal beds and staggered vertical joints, with deeper rustication below the belt.
    low=z<.444 and not side
    course=(z-.04)/(.079 if low else .083 if not side else .12)
    seam=x/(.29 if low else .247 if not side else .34)+.5*(floor(course)%2)
    dh,dw=joint(course),joint(seam)
    edge=clamp(1.30-dh*(11 if low else 20 if not side else 16))
    end=clamp(1.05-dw*(59 if not side else 40))
    shade-=(.29 if low else .11 if not side else .064)*edge+(.09 if not side else .048)*end
    dirt+=noise(floor(seam)*6.3,floor(course)*4.1)*4
    return dim(tint((214,203,178) if not side else (202,192,170),dirt),shade)

def damage(canvas,points,weight):
    # Spalled cracks with short tributaries.
    canvas.path(points,(95,84,68),weight*2.9,.34)
    canvas.path(points,(57,50,42),weight,.79)
    for i in range(2,len(points)-1,3):
        x,y=points[i]
        canvas.path([(x,y),(x+.012*grain(),y-.013),(x+.025*grain(),y-.021)],(65,60,51),weight*.8,.6)

def zinc(u,v,top):
    x=2*u
    t=1.62*v+.38 if top else v*.704
    st=x/.08
    variation=noise(floor(st)*4.31,.23)*7+noise(95*x,t*4)*4
    variation+=noise(x*4,t*3)*8+noise(13*x,t*13)*6+noise(63*x,t*60)*3+grain()*4
    f=.93+.055*noise(156*x,t*4+21)
    if top:
        # Scorched area feathered by the wind around one flue.
        q=hypot((x-.41)/.35,(t-1.32)/.45)+.28*noise(x*8,t*9)+.16*noise(x*32,t*30)
        f-=.60*clamp(1.16-q)
        f-=.09*clamp(.65-q+noise(x*45,t*41))
        for cx in (.5,1.5):
            dx,dy=max(0,abs(x-cx)-.082),max(0,abs(t-1.2)-.052)
            f-=.33*exp(-hypot(dx,dy)*12)
        f-=.19*exp(-(2-t)*28)+.10*exp(-(t-.38)*34)
        lap=(t+.14*(floor(st)%3))/.65
    else:
        q=hypot((x-1.78)/.24,(t-.31)/.29)+.32*noise(x*12,t*12)+.12*grain()
        f-=.31*clamp(.92-q)
        dx,dy=max(0,abs((x%.5)-.25)-.085),max(0,abs(t-.24)-.16)
        f-=.24*exp(-hypot(dx,dy)*24)
        f-=.18*exp(-t*44)+.16*exp(-abs(t-.475)*60)
        lap=(t+.1*(floor(st)%2))/.32
    # Standing seams run continuously through both changes in roof pitch.
    s=st%1
    f-=.32*clamp(1.1-joint(st)*15)+.16*exp(-s*10)
    f+=.115*exp(-((s-.916)*18)**2)
    f-=.18*clamp(1.15-joint(lap)*103)
    return dim(tint((123,135,145) if top else (113,125,136),variation),f)

def iron_panel():
    c=Canvas('ferronnerie',0,928,512,96)
    c.fill(lambda u,v: tint((149,142,123),-33*(1-v)**3-37*v**7-25*clamp(1-abs(u%.5-.25)*8)+noise(u*33,v*4)*6+grain()*3))
    iron=(32,39,36)
    def stroke(points,r=3):
        c.path(points,(70,60,52),r+2.4,.42)
        c.path(points,iron,r)
    for j in range(8):
        x=(j+.5)/8
        stroke([(x-.0625,0),(x-.0625,1)],5)
        stroke([(x,0),(x,1)],3.8)
        for s in (1,-1):
            for t in (1,-1):
                points=[(x,.50)]
                for i in range(34):
                    a=i/33
                    angle=-2.70+pi*2.12*a
                    r=.90-.73*a
                    points.append((x+s*(.031+.026*r*cos(angle)),.50+t*(.20+.205*r*sin(angle))))
                stroke(points,3.25)
            stroke([(x,.22),(x+s*.053,.5),(x,.78)],2.8)
        c.poly([(x-.013,.5),(x,.38),(x+.013,.5),(x,.62)],iron)
        c.box(x-.068,.78,x-.057,.93,iron)
        c.box(x-.068,.08,x-.057,.2,iron)
    c.box(.994,0,1,1,iron)
    for v,r in [(.035,7),(.14,3),(.86,3),(.965,8)]:
        stroke([(0,v),(1,v)],r)


def broken(c,x,y,w,h,whole=False):
    # Dark, closed interior, a few chipped edges and hairline cracks.
    xx=x+w*(.48+grain()*.22)
    yy=y+h*(.48+grain()*.22)
    a=rng.random()*2*pi
    pts=[]
    for i in range(14):
        a+=rng.uniform(.25,.60)
        r=rng.uniform(.18,.67) if not whole else rng.uniform(.42,1.35)
        px=min(x+w,max(x,xx+w*r*cos(a)))
        py=min(y+h,max(y,yy+h*r*sin(a)))
        pts.append((px,py))
        if i%3==0:
            c.path([(xx,yy),(px,py),(x+w*round((px-x)/w),y+h*round((py-y)/h))],(10,14,16),1.3,.92)
    c.poly(pts,(10,14,16))
    c.path(pts[2:5],(113,127,122),1,.81)

def french(i):
    c=Canvas('sash%d'%i,768+i%3*84,192+i//3*106,84,106)
    def pane(u,v):
        k=(7*sin(i*4+int(u*2)*4+int(v*3)*2)+noise(16*u,3*v)*5+grain()*3)
        rim=min(joint(u*2)*.5,joint(v*3)/3)
        k+=v*20-9-21*exp(-rim*34)
        if (u-.45*v+.22*i)%1<.15: k+=8
        if i in (4,6,8): k-=10
        return tint((47,57,64),k)
    c.fill(pane)
    for _ in range([1,4,2,0,5,2,4,3,2][i]):
        a=rng.randrange(2)
        b=rng.randrange(3)
        broken(c,a*.5+.035,b/3+.028,.43,.276,rng.random()<.43)
    if i==6: c.box(0,0,.48,1,(15,18,18),.92)
    # Slim stiles, seal and glazing bars.
    for x,r in [(0,9),(.5,4),(1,9)]:
        c.path([(x,0),(x,1)],(24,28,25),r+3)
        c.path([(x,0),(x,1)],(99,99,84),r)
        c.path([(x-.015,0),(x-.015,1)],(151,146,122),1)
    for y,r in [(0,11),(.333,3),(.667,3),(1,9)]:
        c.path([(0,y),(1,y)],(20,25,23),r+2.7)
        c.path([(0,y),(1,y)],(92,92,78),r)
        c.path([(0,y+.012),(1,y+.012)],(132,132,110),1.2)
    c.box(.492,.235,.515,.32,(45,48,42))

WOODS = [(44,64,55),(88,48,42)]
CLOTH = [(70,96,82),(148,75,58)]
def shop_paint(i):
    c=Canvas('shop%d'%i,512+256*i,512,256,176)
    wood=WOODS[i]
    def paint(u,v):
        n=grain()*4+noise(u*71,v*5)*6+noise(u*19,v*12)*5
        if .04<u<.235 or .282<u<.95:
            if .142<v<.827:
                n+=15*v-12+13*int(.14<(u-v*.19)%1<.22)+noise(16*u,4*v)*9
                n-=15*(v>.70 or u<.091)
                return tint((47,58,63),n)
        return tint(wood,n-19*(1-v)**5)
    c.fill(paint)
    def bevel(x,y,X,Y):
        c.path([(x,Y),(x,y),(X,y),(X,Y),(x,Y)],(20,25,22),4)
        c.path([(x+.004,Y-.009),(X-.004,Y-.009),(X-.004,y+.008)],tint(wood,42),1.6)
        c.path([(x,y+.01),(X,y+.01)],tint(wood,19),1.1)
    for j in range(4):
        x=.282+.167*j
        if j!=i+1: broken(c,x+.006,.154,.152,.487,(j+i)%3==0)
        if (j+i)%2: broken(c,x+.006,.686,.152,.118)
        bevel(x+.008,.029,x+.163,.118)
    broken(c,.051,.163,.077,.477)
    bevel(.052,.026,.218,.125)
    for x in (.04,.14,.235,.282,.449,.616,.783,.95):
        w=2.9 if .3<x<.9 or x==.14 else 5
        c.path([(x,.14),(x,.826)],(18,23,21),w+2)
        c.path([(x,.14),(x,.826)],tint(wood,12),w)
        c.path([(x-.005,.14),(x-.005,.826)],tint(wood,43),1)
    for y,w in ((.147,5),(.666,5),(.822,5)):
        c.path([(.03,y),(.97,y)],(23,27,26),w+2.6)
        c.path([(.03,y),(.97,y)],tint(wood,12),w)
        c.path([(.03,y+.009),(.97,y+.009)],tint(wood,36),1.2)
    for x in (.018,.258,.976):
        for d in (-.014,0,.014):
            c.path([(x+d,.027),(x+d,.814)],tint(wood,27 if d else -15),1.8)
        bevel(x-.02,.04,x+.02,.17)
        c.box(x-.022,.77,x+.022,.806,tint(wood,27))
    c.box(.199,.28,.221,.408,(32,31,24))
    c.box(.202,.287,.212,.399,(151,127,78))
    # Recessed, unlettered fascia.
    bevel(.021,.857,.979,.982)
    c.box(.036,.885,.963,.958,tint(wood,8),.54)

    def awning(u,v):
        t=u*13
        n=grain()*4+noise(42*u,3*v)*6+noise(9*u,v*8)*7
        n+=sin(t*2*pi)*6-24*exp(-v*15)-17*exp(-(1-v)*19)
        n-=22*exp(-joint(t-.5)*40)
        color=CLOTH[i] if floor(t)%2==0 else (192,171,135)
        return tint(color,n)
    c=Canvas('canvas%d'%i,512+i*256,688,256,80).fill(awning)
    for y in (.078,.269,.95):
        c.path([(0,y),(1,y)],(74,58,43),1.2,.65)
    if i==0:
        c.poly([(.596,.0),(.607,.51),(.623,.57),(.619,.16),(.656,0)],(41,44,36),.83)

def roller(u,v):
    t=(v+exp(-((u-.6)*7)**2)*.075*(1-v)+.025*sin(9*u))*11
    rust=clamp(noise(u*12,3*v)+noise(u*32,5*v)*.68-.39)
    n=grain()*5+noise(u*84,v*5)*10+noise(4*u,7*v)*13
    n+=23*(t%1)-41*clamp(1.28-joint(t)*9)-30*(v**3+exp(-min(u,1-u)*19))
    return mix(tint((131,135,131),n),(83,59,42),rust*.78)

def block(u,v):
    row=(v*6)
    col=u*2.5+.5*(floor(row)%2)
    n=noise(floor(col)*5,floor(row)*2)*12+noise(u*11,v*6)*10+grain()*6
    n-=29*exp(-min(u,1-u)*21)+69*v**4+29*(1-v)**4
    n-=30*max(0,noise(32*u,2*v))*v*v
    n-=35*max(clamp(1.35-joint(row)*13),clamp(1.25-joint(col)*37))
    return tint((189,164,130),n)

def louvre(u,v):
    n=noise(u*19,v*3)*7+noise(u*4,v*12)*9+grain()*4
    if .103<u<.897 and min(v,1-v,abs(v-.49))>.066:
        n+=23*(v*18%1)-37*exp(-(v*18%1)*7)-10
    elif v<.1 or v>.9: n+=10
    if .38<abs(v-.5)<.407: n-=28
    return tint((85,99,85),n)

def chip(u,v):
    n=grain()*3+noise(u*19,v*4)*6+noise(73*u,v*5)*4
    n-=23*exp(-min(u,1-u)*40)+27*exp(-min(v,1-v)*26)
    n-=18*clamp(1-joint(u*7)*42)
    n-=10*max(0,noise(u*49,v*1.6))
    return tint((210,198,171),n)

def corrugation(u,v):
    n=grain()*5+noise(u*9,v*7)*10+noise(u*25,v*4)*6
    n-=28*exp(-min(u,1-u,v,1-v)*16)+22*clamp(1-joint(3*u)*21)
    return tint((106,118,128),n)

def freeze(u,v):
    # Small dentils over a cavetto and an incised bead.
    w=abs((u*5)%1-.5)
    tone=grain()*3+noise(u*26,v*3)*6-9
    tone-=30*v**5+20*exp(-abs(v-.129)*60)
    if v>.39 and v<.925:
        tone+=10 if w<.297 and v>.47 else -57
        if w<.297 and (.46<v<.52 or w>.25): tone-=19
    if .195<v<.30: tone+=11
    return tint((205,193,168),tone)

def casing(u,v):
    # Map the outer and inner edges of the stone architraves across v.
    tone=grain()*3+noise(u*19,v*2)*6+noise(u*39,v*4)*3
    tone-=44*exp(-v*13)+29*exp(-(1-v)*17)+31*exp(-abs(v-.68)*40)
    tone+=6*exp(-abs(v-.76)*26)
    return tint((215,203,178),tone)

def make_atlas():
    print("Painting masonry and zinc",flush=True)
    c=Canvas('front',0,0,512,480).fill(ashlar)
    damage(c,[(.568,.553),(.582,.559),(.592,.545),(.592,.534),(.609,.528),(.61,.50),(.629,.476),(.625,.459)],1.18)
    damage(c,[(.42,.824),(.436,.81),(.431,.799),(.45,.786),(.47,.768),(.474,.752)],.99)
    damage(c,[(.045,.304),(.036,.293),(.039,.281),(.021,.27),(.02,.252)],1.25)
    Canvas('party',512,192,256,320).fill(lambda u,v:ashlar(u,v,True))
    Canvas('top',0,480,512,448).fill(lambda u,v:zinc(u,v,True))
    Canvas('pente',512,0,512,192).fill(lambda u,v:zinc(u,v,False))
    iron_panel()
    for i in range(9): french(i)
    for i in range(2): shop_paint(i)
    Canvas('roller',512,768,240,80).fill(roller)
    Canvas('brick',752,768,160,80).fill(block)
    Canvas('louvre',912,768,56,80).fill(louvre)
    Canvas('timber',968,768,56,80).fill(lambda u,v:tint((127,117,97),grain()*6+noise(30*u,v*3)*14+noise(u*17,v)*13-36*exp(-min(u,1-u)*20)))
    Canvas('stone',512,848,240,80).fill(chip)
    Canvas('lead',752,848,128,80).fill(corrugation)
    for i,(name,col) in enumerate([('iron',(42,49,46)),('hole',(17,20,20)),('clay',(114,64,45)),('shard',(100,123,126))]):
        Canvas(name,880+36*i,848,36,80).fill(lambda u,v:tint(col,noise(12*u,5*v)*8+grain()*4-20*v**3))
    Canvas('bead',512,928,136,96).fill(casing)
    Canvas('frieze',648,928,216,96).fill(freeze)
    for i in range(2):
        Canvas('wood%d'%i,864+i*80,928,80,96).fill(lambda u,v:tint(WOODS[i],noise(u*22,4*v)*6+grain()*4+8-22*exp(-min(u,1-u)*23)))
    data=array('f',[1.0])*(4*N*N)
    for c in tiles.values():
        c.deposit(data)
        c.p=[]
    im=bpy.data.images.new("Rue du Levant",width=N,height=N,alpha=False,float_buffer=False)
    im.pixels.foreach_set(data)
    im.update()
    im.file_format='JPEG'
    return im


# Mesh construction. Vertices are shared per mesh, UVs are stored per corner.
def rect(u=0,v=0,U=1,V=1):
    return [(u,v),(U,v),(U,V),(u,V)]
def front(l,r,d,z,h):
    return [(l,d,z),(r,d,z),(r,d,h),(l,d,h)]
def plan(l,r,d,e,z):
    return [(l,d,z),(r,d,z),(r,e,z),(l,e,z)]
def normuv(points):
    a,b=zip(*points)
    da=max(max(a)-min(a),1e-6)
    db=max(max(b)-min(b),1e-6)
    return [((x-min(a))/da,(y-min(b))/db) for x,y in points]

class Part:
    def __init__(self,name):
        self.name=name
        self.pts=[]
        self.lookup={}
        self.faces=[]
        self.material=[]
        self.uv=[]
    def vertex(self,p):
        x,d,z=p
        k=(round(x,7),round(d-1,7),round(z,7))
        if k not in self.lookup:
            self.lookup[k]=len(self.pts)
            self.pts.append(k)
        return self.lookup[k]
    def face(self,verts,tex='stone',uv=None,mat='Stone',rev=False):
        if uv is None:
            uv=rect() if len(verts)==4 else [(0,0),(1,0),(.5,1)]
        if rev:
            verts=verts[::-1]
            uv=uv[::-1]
        assert len(verts)==len(uv) and len(verts)>2
        ids=[self.vertex(p) for p in verts]
        assert len(set(ids))==len(ids),verts
        self.faces.append(ids)
        t=tiles[tex]
        self.uv.extend([((t.x+.5+u*(t.w-1))/N,(t.y+.5+v*(t.h-1))/N) for u,v in uv])
        self.material.append(mat)
    def run(self,l,r,p,tex='stone',mat='Stone',closed=False,end=True,face_tex=None,face_uv=None):
        # Extruded profile. For courses fixed to masonry, the back is buried.
        for a,((d,z),(e,h)) in enumerate(zip(p,p[1:]+([p[0]] if closed else []))):
            self.face([(l,d,z),(r,d,z),(r,e,h),(l,e,h)],
                      (face_tex or {}).get(a,tex),(face_uv or {}).get(a),mat)
        if end:
            for x in [l,r]:
                self.face([(x,d,z) for d,z in p],tex,normuv(p),mat,rev=x==r)
    def box(self,l,r,d,e,z,h,tex='stone',mat='Stone',**kwargs):
        self.run(l,r,[(e,z),(d,z),(d,h),(e,h)],tex,mat,**kwargs)
    def make(self,root,mats):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.pts,[],self.faces)
        uvmap=mesh.uv_layers.new(name='Atlas')
        uvmap.uv.foreach_set('vector',array('f',(f for pair in self.uv for f in pair)))
        names=[k for k in COLORS if k in self.material]
        for n in names: mesh.materials.append(mats[n])
        mesh.polygons.foreach_set('material_index',[names.index(n) for n in self.material])
        assert not mesh.validate(verbose=True)
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(ob)
        ob.parent=root
        print(self.name,sum(len(f)-2 for f in self.faces),"triangles")

def shell(w):
    # The masonry is cut into spandrels and piers. There is no wall behind the glass.
    def panel(l,r,z,h):
        w.face(front(l,r,.08,z,h),'front',rect((l+1)*.5,z/1.9,(r+1)*.5,h/1.9))
    last=0
    for n,(z,h) in enumerate([(.04,.42)]+LEVELS):
        panel(-1,1,last,z)
        edge=-1
        for x in ([-.5,.5] if not n else BAYS):
            half=.10 if n else .43
            panel(edge,x-half,z,h)
            edge=x+half
        panel(edge,1,z,h)
        last=h
    panel(-1,1,last,1.9)
    section=[(.08,0)]+MANSARD+[(2,0)]
    for x in [-1,1]:
        w.face([(x,d,z) for d,z in section],'party',[(d/2,z/2.5) for d,z in section],rev=x==1)
    w.face(front(-1,1,2,0,2.479),'party',rect(0,0,1,2.479/2.5),rev=True)
    w.face(front(-1,1,2,2.479,2.50),'bead',rev=True)
    w.face(plan(-1,1,.08,2,0),'stone',rev=True)
    # Low plinth and channelled shop piers.
    w.box(-1,1,.056,.08,0,.04,face_uv={1:rect(0,0,1,.10)})
    for x in [-1,.96]:
        for z,h in [(.04,.44),(.47,.77),(.80,1.41),(1.44,1.72)]:
            w.face(front(x,x+.04,.068,z,h),'bead',[(0,0),(0,1),(1,1),(1,0)])
            for i in [x,x+.04]:
                w.face([(i,.068,z),(i,.08,z),(i,.08,h),(i,.068,h)],rev=(i==x))
    # Course under the first windows, frieze below the stepped eaves.
    w.run(-1,1,[(.08,.44),(.057,.44),(.050,.451),(.050,.47),(.08,.47)])
    for i in range(4):
        w.face(front(i*.5-1,i*.5-.5,.059,1.72,1.80),'frieze')
    for x in [-1,1]:
        w.face([(x,.059,1.72),(x,.08,1.72),(x,.08,1.80),(x,.059,1.80)],rev=x<0)
    w.face(plan(-1,1,.059,.08,1.72),rev=True)
    for n in range(20):
        x=-.95+n*.10
        w.box(x-.027,x+.027,.046,.059,1.758,1.795)
    w.run(-1,1,EAVES,face_tex={4:'bead',7:'bead'})
    for z in (.8,1.44):
        w.box(-1,1,.01,.08,z-.03,z,face_tex={1:'bead'})
        for x in BAYS:
            for s in [-1,1]:
                m=x+.17*s
                w.run(m-.022,m+.022,[(.08,z-.092),(.058,z-.092),(.026,z-.03),(.08,z-.03)])

def board(w,x,z,length,angle,width):
    def coord(i,j,d):
        return (x+i*cos(angle)-j*sin(angle),d,z+i*sin(angle)+j*cos(angle))
    cut=[(-length/2,-width/2),(length/2,-width/2),(length/2,width/2),(-length/2,width/2)]
    a=[coord(i,j,.051) for i,j in cut]
    b=[coord(i,j,.065) for i,j in cut]
    w.face(a,'timber',[(0,0),(0,1),(1,1),(1,0)],'Trim')
    w.face(b,'timber',[(0,0),(0,1),(1,1),(1,0)],'Trim',rev=True)
    for i in range(4):
        j=(i+1)%4
        w.face([a[i],b[i],b[j],a[j]],'timber',mat='Trim')

def windows(w):
    for f,(z,h) in enumerate(LEVELS):
        for b,x in enumerate(BAYS):
            def outline(edge,d):
                return front(x-.10-edge,x+.10+edge,d,z-edge,h+edge)
            loops=[outline(.025,.080),outline(.019,.065),outline(0,.065),outline(0,.11)]
            for n,(a,c) in enumerate(zip(loops,loops[1:])):
                for i in range(4):
                    j=(i+1)%4
                    w.face([a[i],a[j],c[j],c[i]],['stone','bead','stone'][n],
                           [rect(0,.1,1,.65),rect(),rect(0,.4,1,.02)][n])
            style=[[3,7,0,6],[4,0,2,5],[2,6,3,0],[0,5,1,4]][f][b]
            w.face(loops[-1],'sash%d'%style,mat='Dark')
            w.box(x-.136,x+.136,.047,.066,z-.024,z-.006,face_tex={1:'bead'},closed=True)
            if f==1:
                w.run(x-.151,x+.151,[(.08,1.095),(.062,1.095),(.04,1.108),(.04,1.121),(.08,1.121)],
                      face_tex={2:'bead'})
                for dx in [-.112,.112]:
                    w.run(x+dx-.014,x+dx+.014,[(.079,1.042),(.061,1.042),(.048,1.095),(.079,1.095)])
            if f==3:
                # Tapered keystones on the short attic-storey windows.
                crown=[(x-.019,.054,h),(x+.019,.054,h),(x+.032,.049,h+.048),(x-.032,.049,h+.048)]
                w.face(crown,'bead')
                for j in range(4):
                    a,c=crown[j],crown[(j+1)%4]
                    w.face([a,(a[0],.08,a[2]),(c[0],.08,c[2]),c])
            if (f,b) in [(0,0),(1,2),(2,3),(3,1),(2,0)]:
                for s in [-1,1]:
                    cx=x+.165*s
                    w.box(cx-.035,cx+.035,.061,.08,z+.001,h-.001,'louvre','Trim')
            if (f,b) in [(0,3),(2,1)]:
                mid=(z+h)/2
                board(w,x,mid-.041,.249,.061,.037)
                board(w,x,mid+.026,.245,-.128,.041)
                if f==0: board(w,x,mid+.081,.244,-.060,.029)

def railings(iron):
    for z in [.8,1.44]:
        # One continuous opaque panel per balcony with repeated forged motifs.
        for x in [-1,0]:
            for d in [.012,.018]:
                iron.face(front(x,x+1,d,z,z+.082),'ferronnerie',mat='Iron',rev=d>.012)
        for x in [-1,1]:
            iron.face([(x,.012,z),(x,.018,z),(x,.018,z+.082),(x,.012,z+.082)],'iron',mat='Iron',rev=x<0)
        iron.box(-1,1,.010,.020,z+.082,z+.090,'iron','Iron',closed=True)


def roof(r):
    for i,((d,z),(e,h)) in enumerate(zip(MANSARD,MANSARD[1:])):
        v=[0,.676,1,0]
        r.face([(-1,d,z),(1,d,z),(1,e,h),(-1,e,h)],
               'top' if i==2 else 'pente',rect() if i==2 else rect(0,v[i],1,v[i+1]),'Zinc')
    # Low triangular folds on the steep and intermediate pitches. Both ends
    # taper into the adjacent zinc work, leaving the flat top exactly at 2.50.
    for k in range(1,25):
        x=-1+.080*k
        peaks=[(.075,1.900),(.195,2.363),(.38,2.50)]
        for j in range(2):
            d,z=MANSARD[j]
            e,h=MANSARD[j+1]
            p,q=peaks[j:j+2]
            for s in [-1,1]:
                r.face([(x+s*.004,d,z),(x,*p),(x,*q),(x+s*.004,e,h)],'lead',
                       rect(.12 if s==-1 else .30,.02,.25 if s==-1 else .34,.93),'Zinc',rev=s==1)
    # Rolled joint over the brisis.
    r.run(-1,1,[(.198,2.345),(.193,2.355),(.198,2.364),(.205,2.368),(.215,2.369),(.216,2.365)],'lead','Zinc')
    for i,x in enumerate(BAYS): dormer(r,x,i)
    for x in [-.5,.5]: chimney(r,x)

def dormer(r,x,b):
    # The face sits just clear of the lower slope at the foot of each dormer.
    r.box(x-.085,x+.085,.085,.134,1.977,2.00,face_tex={1:'bead'})
    for s in [-1,1]:
        a=x+.063*s
        r.box(a-.013,a+.013,.098,.176,2.,2.24,face_tex={1:'bead'},
              face_uv={1:[(0,0),(0,1),(1,1),(1,0)]})
    r.face(front(x-.05,x+.05,.104,2.,2.24),'sash%d'%[4,3,8,5][b],mat='Dark')
    r.box(x-.097,x+.097,.084,.178,2.24,2.253,'lead','Zinc')
    def curve(rx,rz,d):
        return [(x+rx*cos(pi*i/8),d,2.253+rz*sin(pi*i/8)) for i in range(9)]
    outer=curve(.097,.077,.084)
    inner=curve(.078,.058,.084)
    back=curve(.097,.077,.197)
    face=curve(.078,.058,.103)
    for i in range(8):
        j=i+1
        r.face([outer[i],back[i],back[j],outer[j]],'lead',rect(.08,.12,.92,.76),'Zinc')
        r.face([outer[i],outer[j],inner[j],inner[i]],'bead',mat='Stone')
        r.face([inner[i],inner[j],face[j],face[i]],'lead',mat='Zinc')
    r.face(face,'lead',normuv([(a,z) for a,d,z in face]),'Zinc')

def chimney(r,x):
    r.run(x-.096,x+.096,[(1.268,2.497),(1.132,2.497),(1.143,2.519),(1.257,2.519)],
          'lead','Zinc',closed=True)
    r.box(x-.080,x+.080,1.15,1.25,2.515,2.691,'brick',closed=True)
    r.box(x-.076,x+.076,1.154,1.246,2.690,2.699,face_tex={1:'bead'},closed=True)
    r.box(x-.08,x+.08,1.15,1.25,2.698,2.72,face_tex={1:'bead',2:'stone'},closed=True)
    for a in [x-.052,x,x+.052]:
        def ring(z,radius):
            return [(a+radius*cos(pi*i/3),1.20+radius*sin(pi*i/3),z) for i in range(6)]
        foot=ring(2.72,.020)
        lip=ring(2.781,.0175)
        mouth=ring(2.80,.023)
        inside=ring(2.80,.015)
        for i in range(6):
            j=(i+1)%6
            r.face([foot[i],foot[j],lip[j],lip[i]],'clay',rect(.06,.02,.98,.85))
            r.face([lip[i],lip[j],mouth[j],mouth[i]],'clay',rect(.05,.93,.95,.24))
            r.face([mouth[i],mouth[j],inside[j],inside[i]],'clay',rect(.06,.23,.98,.98))
        r.face(inside,'hole',normuv([(u,d) for u,d,z in inside]),'Dark')


def shop(s,i):
    mid=i-.5
    sign=1 if i==0 else -1
    def loc(u,d,v): return (mid+sign*(u-.5)*.86,d,.04+v*.38)
    def face(points,tex,uv,mat='Trim'):
        s.face(points,tex,uv,mat,rev=i==1)
    name='shop%d'%i
    wood='wood%d'%i
    # Full-height pilasters, recessed door, transoms and window in a rebated timber frame.
    v=.824
    path=[(0,.08),(0,.059),(.04,.059),(.04,.116),(.235,.116),(.235,.059),(.282,.059),(.282,.096),
          (.95,.096),(.95,.059),(1,.059),(1,.08)]
    for (u,d),(U,D) in zip(path,path[1:]):
        points=[loc(u,d,0),loc(U,D,0),loc(U,D,v),loc(u,d,v)]
        if u==U:
            face(points,wood,rect())
        else:
            face(points,name,rect(u,0,U,v),'Dark' if u==.282 else 'Trim')
            if d>.08:
                face([loc(u,.08,0),loc(U,.08,0),loc(U,d,0),loc(u,d,0)],'stone',rect(),'Stone')
    s.box(mid-.43,mid+.43,.056,.119,.04+.38*v,.42,wood,'Trim',
          face_tex={1:name},face_uv={1:rect(0 if i==0 else 1,v,1 if i==0 else 0,1)})
    s.box(mid-.434,mid+.434,.047,.079,.412,.424,wood,'Trim')
    l,r=sorted([loc(k,0,0)[0] for k in [.282,.95]])
    s.box(l,r,.052,.096,.087,.099,wood,'Trim')
    if i:
        # Creased sheet with the lower lip kicked out.
        bends=[(0,.062,.208),(.22,.063,.202),(.40,.059,.214),(.50,.042,.233),(.62,.054,.222),(.78,.063,.211),(1,.063,.21)]
        for (u,d,z),(U,D,Z) in zip(bends,bends[1:]):
            x=l+(r-l)*u
            X=l+(r-l)*U
            s.face([(x,d,z),(X,D,Z),(X,.066,.353),(x,.066,.353)],'roller',rect(u,0,U,1),'Iron')
            s.face([(x,d-.002,z-.007),(X,D-.002,Z-.007),(X,D,Z),(x,d,z)],'iron',mat='Iron')
    # Canvas with a scalloped hem. Different-sized tears interrupt both hems.
    cloth='canvas%d'%i
    def aw(u,t):
        return (mid+(u-.5)*.866,.020+.039*t,.338+.024*t)
    contours=[[(0,0),(.292,0),(.310,.28),(.31,1),(0,1)],
              [(.328,0),(1,0),(1,1),(.31,1),(.310,.28)]]
    if i==0:
        contours=[[(0,0),(.596,0),(.616,.478),(.616,1),(0,1)],
                  [(.651,0),(1,0),(1,1),(.616,1),(.616,.478),(.625,.16)]]
    for contour in contours:
        s.face([aw(*p) for p in contour],cloth,[(u,.265+.735*t) for u,t in contour],'Trim')
    for j in range(13):
        a,b=j/13,(j+1)/13
        if not i and j==7: b=.596
        if not i and j==8: a=.651
        if i and j==3: b=.292
        if i and j==4: a=.328
        h=.321+grain()*.002
        z=h-.006 if j!=7 or i else h-.019
        x=aw(a,0)[0]
        X=aw(b,0)[0]
        s.face([(x,.02,h),((x+X)*.5,.02,z),(X,.02,h),(X,.02,.338),(x,.02,.338)],
               cloth,[(a,.06),((a+b)/2,0),(b,.06),(b,.265),(a,.265)],'Trim')
    # Slender stays at the ends.
    for x in [mid-.415,mid+.415]:
        s.face([(x,.020,.338),(x,.059,.284),(x,.059,.296),(x,.020,.344)],'iron',mat='Iron')

def debris(d):
    for i,x in enumerate([-.931,-.867,-.817,-.326,-.29,.046,.174,.65,.701,.765,.937]):
        a=rng.uniform(.011,.028)
        v=rng.uniform(.029,.042)
        y=min(.043,v)
        h=a*rng.uniform(.7,1.35)
        bottom=[(x-a,y-a*.6,0),(x+a*.6,y-a*.85,0),(x+a,y+a*.5,0),(x-a*.4,y+a*.5,0)]
        p=(x-.25*a,y,h)
        q=(x+.48*a,y-.3*a,h*.73)
        for points in [[bottom[0],bottom[1],q,p],[bottom[1],bottom[2],q],[bottom[2],bottom[3],p,q],[bottom[3],bottom[0],p]]:
            d.face(points,'stone')
        d.face(bottom,rev=True)
    for i in range(17):
        x=rng.uniform(-.962,.962)
        y=rng.uniform(.008,.044)
        a=rng.uniform(.004,.011)
        d.face([(x-a,y,.001),(x+a,y-.005,.002),(x+a*grain(),y+.01,rng.uniform(.001,.01))],
               'shard' if i%3 else 'hole',mat='Dark')

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    im=make_atlas()
    root=bpy.data.objects.new(NAME,None)
    bpy.context.collection.objects.link(root)
    mats={}
    for name in COLORS:
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        nodes=m.node_tree.nodes
        bs=nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value=.91 if name!='Dark' else .87
        bs.inputs['Metallic'].default_value=0
        tx=nodes.new('ShaderNodeTexImage')
        tx.image=im
        tx.location=(-480,260)
        m.node_tree.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        mats[name]=m
    w,r,i,s,d=[Part(x) for x in ['Walls','Roof','Ironwork','Shops','Debris']]
    shell(w)
    windows(w)
    railings(i)
    roof(r)
    shop(s,0)
    shop(s,1)
    debris(d)
    for obj in [w,r,i,s,d]:
        obj.make(root,mats)
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT),export_format='GLB',export_yup=True,export_apply=True,
        export_materials='EXPORT',export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_keep_originals=False,export_cameras=False,export_lights=False,export_animations=False,
        export_texcoords=True,export_normals=True,export_tangents=False,export_vertex_color='NONE')


def preview(quick=False,azimuth=26,altitude=50):
    """Only the imported game meshes are in the scene before this step."""
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=6 if quick else 8
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_min_samples=4
    scene.cycles.adaptive_threshold=.038
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=2
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1500
    scene.render.resolution_y=1640
    scene.render.resolution_percentage=70 if quick else 90
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=str(HERE/('test.png' if quick else 'preview.png'))
    scene.view_settings.view_transform='Standard'
    scene.view_settings.exposure=0
    world=bpy.data.worlds.new("Overcast")
    scene.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.75,.83,.95,1)
    bg.inputs[1].default_value=.68
    cd=bpy.data.cameras.new('Preview')
    cam=bpy.data.objects.new('Preview',cd)
    bpy.context.collection.objects.link(cam)
    scene.camera=cam
    cd.type='ORTHO'
    az=math.radians(azimuth)
    el=math.radians(altitude)
    view=Vector((cos(el)*sin(az),-cos(el)*cos(az),sin(el)))
    rot=(-view).to_track_quat('-Z','Y')
    verts=[rot.inverted() @ (o.matrix_world @ v.co) for o in scene.objects if o.type=='MESH' for v in o.data.vertices]
    left,right=min(v.x for v in verts),max(v.x for v in verts)
    bottom,top=min(v.y for v in verts),max(v.y for v in verts)
    cd.ortho_scale=max((right-left)*scene.render.resolution_y/scene.render.resolution_x,top-bottom)*1.125
    cam.rotation_euler=rot.to_euler()
    cam.location=rot@Vector(((left+right)/2,(bottom+top)/2,10))
    def softbox(loc,power,radius,color):
        ld=bpy.data.lights.new('Clouds','AREA')
        ld.shape='DISK'
        ld.size=radius
        ld.color=color
        ld.energy=power
        ob=bpy.data.objects.new('Clouds',ld)
        bpy.context.collection.objects.link(ob)
        ob.location=loc
        ob.rotation_euler=(Vector((0,0,1.1))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    softbox((-3,-4,6),470,3.4,(1.0,.94,.84))
    softbox((3,.2,5),80,4.3,(.79,.88,1.0))
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.001))
    ground=bpy.context.object
    asphalt=bpy.data.materials.new('Preview asphalt')
    ground.data.materials.append(asphalt)
    asphalt.use_nodes=True
    tree=asphalt.node_tree
    nodes=tree.nodes
    bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.98
    tex=nodes.new('ShaderNodeTexCoord')
    noise=nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=115
    noise.inputs['Detail'].default_value=3.5
    ramp=nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(.041,.046,.049,1)
    ramp.color_ramp.elements[1].color=(.145,.147,.146,1)
    tree.links.new(tex.outputs['Object'],noise.inputs['Vector'])
    tree.links.new(noise.outputs['Fac'],ramp.inputs['Fac'])
    tree.links.new(ramp.outputs[0],bs.inputs['Base Color'])
    bpy.ops.render.render(write_still=True)


def read_glb():
    data=OUTPUT.read_bytes()
    magic,version,size,n,kind=struct.unpack_from('<4sIII4s',data)
    assert magic==b'glTF' and version==2 and size==len(data) and kind==b'JSON'
    doc=json.loads(data[20:20+n])
    chunk=data[20+n:]
    assert chunk[4:8]==b'BIN\x00'
    return doc,chunk

def share_sampler():
    # Blender versions that emit a texture record per material can use a
    # single record here. Only the JSON chunk changes. The BIN is untouched.
    doc,chunk=read_glb()
    if len(doc['textures'])==1: return
    src=doc['textures'][0]
    assert all(t==src for t in doc['textures'])
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    doc['textures']=[src]
    header=json.dumps(doc,separators=(',',':'),ensure_ascii=True).encode()
    header+=b' '*(-len(header)%4)
    first=struct.pack('<4sIII4s',b'glTF',2,20+len(header)+len(chunk),len(header),b'JSON')
    OUTPUT.write_bytes(first+header+chunk)

def check_sections(coords):
    def has(ob,x,d,z):
        return (x,round(d,5),round(z,5)) in coords[ob]
    def require(ob,x,points):
        for d,z in points:
            assert has(ob,x,d,z), (ob,x,d,z)
    for x in (-1,1):
        require('Roof',x,[(.08,1.90),(.20,2.36),(.38,2.50),(2,2.50)])
        require('Walls',x,[(.08,0),(2,0),(.08,1.9),(.2,2.36),(.38,2.5),(2,2.5)])
        require('Walls',x,[(.08,1.80),(.0,1.90),(.08,1.90),(.05,.47)]+EAVES)
        for z in (.8,1.44):
            require('Walls',x,[(d,t) for d in (.01,.08) for t in (z-.03,z)])
            require('Ironwork',x,[(.012,z),(.018,z),(.01,z+.09)])
        print(f"Party wall x={x:+d} | mansard, eaves, cornice, slab and top rail endpoints pass")
    for ob in ['Walls','Roof','Ironwork']:
        edges=[{(d,z) for a,d,z in coords[ob] if a==x} for x in [-1,1]]
        assert edges[0]==edges[1], (ob,edges[0]^edges[1])
    for x in BAYS:
        for z,h in LEVELS:
            for side in [-.10,.10]:
                require('Walls',round(x+side,5),[(.11,z),(.11,h)])
        for side in [-.05,.05]:
            require('Roof',round(x+side,5),[(.104,2),(.104,2.24)])
    for x in [-.5,.5]:
        for side in [-.08,.08]:
            require('Roof',round(x+side,5),[(1.15,2.72),(1.25,2.72)])
    print('All window openings, dormer panes and stack caps pass')

def coverage(objects):
    # Near-surface rays catch open reveals and gaps hidden by the opposite wall.
    from mathutils.bvhtree import BVHTree
    verts,faces=[],[]
    for ob in objects:
        base=len(verts)
        verts.extend(ob.matrix_world@v.co for v in ob.data.vertices)
        faces.extend([base+i for i in p.vertices] for p in ob.data.polygons)
    bvh=BVHTree.FromPolygons(verts,faces,all_triangles=True)
    def hit(origin,direction,span):
        point=bvh.ray_cast(Vector(origin),Vector(direction),span)[0]
        assert point is not None, ('Gap',origin,direction)
    for i in range(160):
        x=-1+(i+.37)*2/160
        d=.08+(i+.57)*1.92/160
        high=1.9+.46*clamp((d-.08)/.12)+.14*clamp((d-.20)/.18)
        for j in range(197):
            z=(j+.23)*2.5/197
            hit((x,-1.02,z),(0,1,0),.20 if z<1.9 else .42)
            hit((x,1.1,z),(0,-1,0),.12)
            if z<high-.00001:
                for s in (-1,1): hit((1.1*s,d-1,z),(-s,0,0),.12)
        for j in range(91):
            y=-.92+(j+.63)*1.92/91
            hit((x,y,2.86),(0,0,-1),1)
            hit((x,y,-.04),(0,0,1),.06)
    print('Exterior coverage passed on all six sides')

def verify():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    doc,chunk=read_glb()
    assert not any(doc.get(k) for k in ['cameras','animations','skins'])
    assert 'KHR_lights_punctual' not in doc.get('extensions',{})
    assert not any('uri' in buf for buf in doc['buffers'])
    assert len(doc['images'])==len(doc['textures'])==1
    assert doc['textures'][0]['source']==0
    for img in doc['images']:
        assert img['mimeType']=='image/jpeg' and 'bufferView' in img and 'uri' not in img
        view=doc['bufferViews'][img['bufferView']]
        pos=8+view.get('byteOffset',0)
        jpg=chunk[pos:pos+view['byteLength']]
        assert jpg.startswith(b'\xff\xd8') and jpg.endswith(b'\xff\xd9')
        print('Embedded JPEG',img['bufferView'],'bufferView, no URI,',len(jpg),'bytes')
    for m in doc['materials']:
        settings=m['pbrMetallicRoughness']
        assert settings.get('metallicFactor',1)==0 and .85<=settings['roughnessFactor']<=.95
        assert settings['baseColorTexture']['index']==0
        assert not any(k.endswith('Texture') for k in m)
        assert 'metallicRoughnessTexture' not in settings
    assert {m['name'] for m in doc['materials']}==set(COLORS)
    assert all('TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
               for m in doc['meshes'] for p in m['primitives'])
    bpy.ops.import_scene.gltf(filepath=str(OUTPUT),import_pack_images=True)
    bpy.context.view_layer.update()
    names=['Walls','Roof','Ironwork','Shops','Debris']
    objects=[bpy.data.objects[n] for n in names]
    assert set(bpy.context.scene.objects.keys())==set(names+[NAME])
    root=bpy.data.objects[NAME]
    assert root.type=='EMPTY' and root.parent is None
    assert all(abs(root.matrix_world[i][j]-int(i==j))<1e-6 for i in range(4) for j in range(4))
    print('Root',NAME,'| parent none | identity transform')
    counts={}
    coords={}
    for ob in objects:
        assert ob.parent==root and ob.type=='MESH'
        me=ob.data
        me.calc_loop_triangles()
        assert len(me.uv_layers)==1
        assert len(me.polygons)==len(me.loop_triangles)
        counts[ob.name]=len(me.loop_triangles)
        coords[ob.name]=set()
        for v in me.vertices:
            x,y,z=ob.matrix_world @ v.co
            coords[ob.name].add((round(x,5),round(y+1,5),round(z,5)))
        print(f"{ob.name} | parent {ob.parent.name} | {counts[ob.name]:,} triangles")
    total=sum(counts.values())
    assert total==sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])
    size=OUTPUT.stat().st_size
    extent=[[round(min(v),6),round(max(v),6)] for v in zip(*(ob.matrix_world @ v.co for ob in objects for v in ob.data.vertices))]
    used={m.name for ob in objects for m in ob.data.materials}
    images={n.image for mat in bpy.data.materials if mat.name in used for n in mat.node_tree.nodes if n.type=='TEX_IMAGE'}
    assert len(images)==1 and tuple(next(iter(images)).size)==(1024,1024)
    print('Total',total,'triangles | bounds XYZ',extent,'| GLB',size,'bytes')
    print('Materials',sorted(used),'| atlas 1024 x 1024')
    assert used==set(COLORS) and total<=3000 and size<1500000
    assert extent==[[-1,1],[-1,1],[0,2.8]]
    check_sections(coords)
    coverage(objects)
    return counts,extent,size,doc['images'][0]['bufferView'],len(jpg)



def notes(report,rendered):
    counts,extent,size,view,length=report
    rows=[f"| `{NAME}` | — | 0 |"]
    for name,tri in counts.items():
        rows.append(f"| `{name}` | `{NAME}` | {tri:,} |")
    rows.append(f"| **Total** | | **{sum(counts.values()):,}** |")
    bounds=' · '.join(f"{axis} [{lo:g}, {hi:g}]" for axis,(lo,hi) in zip("XYZ",extent))
    status=("The preview shows the reimported GLB at 50° elevation and 23° from the street normal. "
            "Only the preview scene contains asphalt, lights and a camera." if rendered else "The preview is pending.")
    NOTES.write_text(f"""# Paris facade with two shops

`facade-2-shops.glb` is **{size:,} bytes**. Blender {bpy.app.version_string} measured **{sum(counts.values()):,} triangles** in a fresh process after import. Counts match the binary index buffers.

## Hierarchy

| Object | Parent | Triangles |
| --- | --- | ---: |
{chr(10).join(rows)}

## Placement and tiling

- World bounds in Blender tiles are {bounds}. The root empty has an identity transform at the centre of the footprint at street level. Blender −Y faces the street and maps to glTF +Z.
- Both party walls match. The roof passes through (depth, height) pairs (0.08, 1.90), (0.20, 2.36), (0.38, 2.50) and (2.00, 2.50). The full-width cornice reaches depth 0 at height 1.90. The zinc roll and folded seams sit on the slopes.
- Slab tops meet both edges at 0.80 and 1.44. Their top rails reach 0.89 and 1.53. The checks compare the profiles at x = −1 and x = +1 and test the corners of all 16 window recesses and four dormer panes.
- A grid of rays from all six directions checked for exposed gaps in the exterior. The model is an exterior shell with attached detail meshes.

## Finish

`Stone`, `Zinc`, `Iron`, `Dark` and `Trim` share one UV set and one 1024 × 1024 base-colour JPEG exported at quality 88. The embedded image occupies {length:,} bytes in bufferView {view} and has no URI. Metallic is 0 and roughness ranges from 0.87 to 0.91. There are no other maps.

The green and oxblood shops have unlettered fascias and torn canvas. The right shop has the dented shutter. Broken glass is painted over dark, closed panes. The iron scrollwork is painted on opaque panels.

## Build and limitations

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_facade_2_shops.py` in this folder. The script builds the model, exports it, then launches a clean Blender process for checks and rendering.

{status}

The dormer glass is at depth 0.104 to clear the slope at the specified sill height. The thin rear coping is flush with the back wall to preserve the footprint and the 2.50 roof plane. No requested deliverables were omitted.
""",encoding='utf-8')

if __name__=='__main__':
    if '--check-and-render' in sys.argv:
        report=verify()
        notes(report,False)
        preview(azimuth=23,altitude=50)
        notes(report,True)
    else:
        if not NOTES.exists():
            NOTES.write_text("# Paris facade with two shops\n\nBuilding the GLB. Fresh import checks pending.\n",encoding='utf-8')
        build()
        share_sampler()
        sys.stdout.flush()
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--check-and-render'],
                       cwd=HERE,check=True)

