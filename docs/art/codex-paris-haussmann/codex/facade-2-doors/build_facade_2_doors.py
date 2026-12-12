"""Build the Paris street module. Run from this folder with Blender 5.3.1 in background mode."""
import bpy
from mathutils import Vector
from math import pi, sin, cos, exp, floor, hypot, sqrt, radians, atan2, degrees
from array import array
from pathlib import Path
import json
import random
import struct
import subprocess
import sys

HERE = Path.cwd()
OUT = HERE / 'facade-2-doors.glb'
SCRIPT = Path(__file__).resolve()
ROOT = 'Paris_Facade2Doors'
PARTS = ['Walls', 'Roof', 'Ironwork', 'Door']
MATS = ['Stone', 'Zinc', 'Iron', 'Dark', 'Trim']
BAYS = [-.75, -.25, .25, .75]
LEVELS = [(.50,.75), (.84,1.07), (1.17,1.38), (1.48,1.66)]
STACKS = [-.5, .5]
N = 1024

# The atlas is painted in display RGB. Pixel coordinates start at the bottom left.
# Padding is extruded around each island to prevent seams at smaller mip levels.
pixels = bytearray([92,86,78]) * (N*N)
islands = {}
rng = random.Random(30479)
field = [rng.random()*2-1 for _ in range(65536)]


def noise(x,y):
    i,j = floor(x),floor(y)
    a,b = x-i,y-j
    a *= a*(3-2*a)
    b *= b*(3-2*b)
    q,r = (j&255)*256,((j+1)&255)*256
    i,k = i&255,(i+1)&255
    return ((1-a)*field[q+i]+a*field[q+k])*(1-b)+((1-a)*field[r+i]+a*field[r+k])*b


def cloud(x,y):
    return (noise(x,y)*.56 + noise(2.3*x+9,2.3*y)*.26 +
            noise(5*x,5*y)*.18 + noise(11*x,11*y)*.11 + noise(25*x,25*y)*.06)


def sat(x):
    return min(1.,max(0.,x))


def dark(c,k):
    return c[0]*k,c[1]*k,c[2]*k


def add(c,k):
    return c[0]+k,c[1]+k,c[2]+k


def mix(a,b,k):
    return (a[0]+(b[0]-a[0])*k, a[1]+(b[1]-a[1])*k, a[2]+(b[2]-a[2])*k)


def put(x,y,c,t=1.):
    p = (y*N+x)*3
    if t<1:
        c = mix((pixels[p],pixels[p+1],pixels[p+2]),c,t)
    for a in c:
        pixels[p] = min(235,max(0,int(a+.5)))
        p+=1


class Patch:
    def __init__(self,name,x,y,w,h,pad=4):
        self.x,self.y,self.w,self.h,self.pad = x+pad,y+pad,w-2*pad,h-2*pad,pad
        islands[name]=self

    def uv(self,u,v):
        return (self.x+.5+u*(self.w-1))/N, (self.y+.5+v*(self.h-1))/N

    def fill(self,fn):
        for y in range(self.h):
            for x in range(self.w):
                put(self.x+x,self.y+y,fn(x/(self.w-1),y/(self.h-1),x,y))
        return self

    def bleed(self):
        for j in range(-self.pad,self.h+self.pad):
            y = self.y+j
            for i in range(-self.pad,self.w+self.pad):
                if 0<=i<self.w and 0<=j<self.h:
                    continue
                p = (y*N+self.x+i)*3
                q = ((self.y+min(self.h-1,max(0,j)))*N+self.x+min(self.w-1,max(0,i)))*3
                pixels[p:p+3] = pixels[q:q+3]

    def dot(self,x,y,c,t):
        if 0<=x<self.w and 0<=y<self.h and t>0:
            put(self.x+x,self.y+y,c,t)

    def rect(self,x,y,w,h,c,t=1):
        for j in range(max(0,round(y)), min(self.h,round(y+h))):
            for i in range(max(0,round(x)), min(self.w,round(x+w))):
                self.dot(i,j,c,t)

    def line(self,a,b,w,c,t=1):
        x,y=a
        u,v=b
        h,k = u-x,v-y
        d=max(1e-8,h*h+k*k)
        r=w*.5+.5
        for j in range(max(0,floor(min(y,v)-r)),min(self.h,int(max(y,v)+r)+1)):
            for i in range(max(0,floor(min(x,u)-r)),min(self.w,int(max(x,u)+r)+1)):
                scale=sat(((i-x)*h+(j-y)*k)/d)
                dist=hypot(i-x-scale*h,j-y-scale*k)
                if dist<r:
                    self.dot(i,j,c,t*min(1,r-dist))

    def path(self,pts,w,c,t=1):
        for a,b in zip(pts,pts[1:]):
            self.line(a,b,w,c,t)

    def ellipse(self,x,y,a,b,w,c,t=1,start=0,end=2*pi):
        steps=max(8, int((end-start)*max(a,b)*.8))
        angles=[start+(end-start)*i/steps for i in range(steps+1)]
        self.path([(x+a*cos(k),y+b*sin(k)) for k in angles],w,c,t)

    def poly(self,pts,c,t=1):
        for j in range(max(0,int(min(y for x,y in pts))),min(self.h,1+int(max(y for x,y in pts)))):
            crossings=[]
            for (x1,y1),(x2,y2) in zip(pts,pts[1:]+pts[:1]):
                if (y1<=j<y2) or (y2<=j<y1):
                    crossings.append(x1+(x2-x1)*(j-y1)/(y2-y1))
            crossings.sort()
            for a,b in zip(crossings[::2],crossings[1::2]):
                self.rect(a,j,b-a,1,c,t)


def fracdist(x):
    return abs(x-round(x))


def wear(x,z):
    # Irregular, narrow rivulets among broader wet areas.
    return max(0, .36 + .44*noise(x*22,z*5)+.46*noise(x*84,z*8)+
               .38*noise(x*216,z*11))


def soot(x,z,cx,base,width,height):
    dx,dy=(x-cx)/width,(z-base)/height
    if abs(dx)>1.7 or abs(dy)>1.8:
        return 0.
    mottled = cloud(x*17,z*13)
    return sat((1.03-hypot(dx+.24*dy,dy)+mottled*.68)*1.15)


def stone_wall(front):
    def paint(u,v,i,j):
        x,z = u*2-1, v*(1.90 if front else 2.50)
        n = cloud(x*6+43,z*6)
        f = noise(i*.6,j*.6)
        run = wear(x+21,z)
        cc = (214,203,178) if front else (201,193,173)
        stain = (1-sat(z/.34))**1.5*(.76+.35*n+.38*run)
        cc = mix(cc,(109,105,94),sat(stain))
        lower = front and z < .445
        h = .0675 if lower else .10 if front else .124
        row = (z-(.04 if lower else .45 if front else 0))/h
        joint = (x+(floor(row)%2)*.152+.06)/(.332 if lower else .31)
        rand = noise(floor(joint),floor(row))
        dh,dv=fracdist(row)*h,fracdist(joint)*.31
        # Deep tooled, bevelled courses on the shop level and fine ashlar above.
        b = 15*n+4*f+rand*5-3.5*run
        if lower:
            b -= 54*sat(1-dh/.0065)+19*sat(1-dv/.004)
            b += 16*sat(1-abs((row%1)*h-.006)/.004)
        else:
            b -= max(18*sat(1-dh/.0035),15*sat(1-dv/.003))*(1 if front else .78)
        edge=1-abs(x)
        b -= 16*exp(-edge/.034)
        if not front:
            b -= (17+40*run)*exp(-(2.50-z)/.175)
            b -= 34*exp(-z/.135)
            b -= 7*(noise(u*15,5)+1)*sat((z-1)/1.5)
            return add(cc,b)
        b -= 29*exp(-abs(edge-.038)/.019)
        for ledge in (.44,.77,1.41,1.715,1.80):
            d=ledge-z
            if 0<=d<.28:
                b -= 32*exp(-d/.034)+(17*run+12*run**3)*exp(-d/.103)
        # Painted contact shade is kept in the game, even without runtime AO.
        bx = abs((x+1)%.50-.25)
        for l,(s,t) in enumerate(LEVELS):
            if z<s-.185 or z>t+.133: continue
            b -= 37*exp(-max(0,bx-.116)/.015-max(0,z-t-.022,s-.019-z)/.018)
            if s-.18<z<s and bx<.157:
                b -= (10+27*run**2+33*exp(-abs(bx-.116)/.015))*exp((z-s)/.078)
            if z>t and bx<.15:
                b -= (22+25*run)*exp((t-z)/.049)
        if z<.48:
            b -= 38*exp(-max(0,abs(abs(x)-.75)-.122)/.02-max(0,z-.398,.055-z)/.024)
            arc = hypot(x/.221,max(z-.3,0)/.16)
            b -= 48*exp(-abs(arc-1)*9)
            b -= 15*run*sat((.47-z)*3.3)
        # Smoke rises above a fire-damaged bay.
        burn = max(soot(x,z,-.235,1.36,.165,.39),.77*soot(x,z,-.315,1.66,.19,.246),
                   .64*soot(x,z,.73,.414,.166,.26))
        return mix(add(cc,b),(56+f*4,52+f*4,47+f*4),burn*.82)
    return paint


def chips(p):
    # Chipped stone, radiating hairline fractures. Coordinates are facade space.
    def point(x,z):
        return (.5*(x+1)*(p.w-1),z/1.9*(p.h-1))
    for x,z,s in [(-.48,.62,5),(-.52,.67,2.8),(-.43,.64,1.9),(.506,1.244,4.2),
                  (.462,1.194,2.4),(.56,1.197,2.2),(.33,.244,4),(.405,.264,1.9),
                  (-.917,1.5,2.4),(-.89,1.533,1.4),(-.404,.145,2)]:
        X,Y=point(x,z)
        for a,c,t in [(2.2,(79,68,58),.23),(1.32,(156,140,112),.9),(.83,(83,70,56),1),(.49,(47,44,38),1)]:
            pts=[(X+a*s*cos(k*pi/6)*rng.uniform(.65,1.2),Y+a*s*sin(k*pi/6)*rng.uniform(.61,1.3)) for k in range(12)]
            p.poly(pts,c,t)
        if s>3:
            for k in range(3):
                d=rng.random()*6.28
                pts=[(X,Y)]
                for step in range(rng.randint(3,6)):
                    pts.append((pts[-1][0]+s*cos(d)+rng.uniform(-2,2),pts[-1][1]+s*sin(d)+rng.uniform(-2,2)))
                p.path(pts,.84,(57,51,43),.73)
    for pts in [[(-.51,.636),(-.493,.557),(-.53,.53),(-.528,.482)],
                [(.51,1.24),(.55,1.30),(.532,1.32),(.61,1.368),(.615,1.405)],
                [(.309,.038),(.36,.119),(.353,.176),(.408,.24)]]:
        p.path([point(*pt) for pt in pts],1.15,(68,61,53),.78)


def metal_roof(top):
    def paint(u,v,i,j):
        x=u*2-1
        d=.38+v*1.62 if top else v*.703
        col=u*25
        strip=floor(min(col,24.999))
        a=col-strip
        patina=cloud(x*5+8,d*5+4)
        grain=noise(x*157,d*11)
        f=noise(i*.63,j*.64)
        value=21*patina+4*grain+3*f+11*noise(strip*3,58)+5*cos(2*pi*a)
        # Crimp joints and the returned edge of each folded sheet.
        value += 24*sat(1-abs(a-.118)/.067)-50*sat(1-min(a,1-a)/.067)
        value -= 21*exp(-a/.156)
        row=(d+(.09 if strip%3==0 else 0))/.487 if top else (d+.103*(strip%2))/.38
        value -= 23*sat(1-fracdist(row)/.014)
        value += 11*sat(1-abs(row%1-.024)/.015)
        value += 3*noise(strip,floor(row)+19)
        colr=(116,126,134) if top else (106,118,129)
        if top:
            value -= 24*exp(-v/.027)+25*exp(-(1-v)/.021)
            for stack in STACKS:
                dx,dy=abs(x-stack),abs(d-1.2)
                dist=hypot(max(dx-.08,0),max(dy-.05,0))
                if dist<.38:
                    value -= (50+21*patina)*exp(-dist/.06)
                    if max(dx/.119,dy/.087)<1.:
                        value = value*.45-22+8*grain
                        if max(dx/.119,dy/.087)>.92:
                            value-=27
            fire=max(soot(x,d,-.615,1.416,.338,.28),.74*soot(x,d,-.391,1.577,.255,.213),
                     .76*soot(x,d,.22,.398,.215,.242),.39*soot(x,d,.8,1.76,.137,.14))
        else:
            bx=abs((x+1)%.5-.25)
            value -= 23*exp(-d/.044)+26*exp(-abs(d-.475)/.022)
            value -= 55*exp(-max(0,bx-.09)/.024-max(0,d-.375,.079-d)/.043)
            value -= 17*wear(x,d)*exp(-d/.17)
            fire = max(.92*soot(x,d,-.28,.126,.22,.25),.76*soot(x,d-.323,.22,.398,.215,.242))
        cc=add(colr,value)
        if fire>0:
            cc=mix(cc,(78,64,53),min(.55,fire*2))
            cc=mix(cc,add((33,34,35),value*.56+10*patina),sat(fire*1.5))
        return cc
    return paint


def rosettes(p):
    # Two bays of cast scrolls, painted onto an opaque shadow-coloured backing.
    iron=(34,40,37)
    high=(77,84,73)
    def stroke(pts,w):
        p.path([(x+1,y-1.6) for x,y in pts],w+1,(51,45,38),.46)
        p.path(pts,w,iron)
        if w>3:
            p.path([(x-.55,y+.8) for x,y in pts],.85,high,.70)
    for y,w in [(2,5),(9,2.4),(54,2.1),(61,5)]:
        stroke([(0,y),(p.w,y)],w)
    width=p.w/8
    for i in range(8):
        m=width*(i+.5)
        for x in (m-width/2,m+width/2):
            stroke([(x,3),(x,60)],5)
            for y in (12,49):
                p.rect(x-5,y-2,10,4,iron)
        p.ellipse(m,31.5,16.3,18.8,3.8,iron)
        p.ellipse(m,31.5,10.8,13.1,1.7,iron)
        for sign in (-1,1):
            for flip in (-1,1):
                def loc(x,y):
                    return m+sign*x,31.5+flip*y
                pts=[loc(2,21),loc(14,19),loc(21,11),loc(29,4),loc(35,3)]
                pts += [loc(31+7*cos(k*.32-1.1)*(1-k/40),11+8*sin(k*.32-1.1)*(1-k/40)) for k in range(22)]
                stroke(pts,3.45)
                p.line(loc(0,0),loc(6,7),2.8,iron)
                p.line(loc(24,0),loc(41,0),3,iron)
        p.line((m,10),(m,53),2.6,iron)
        p.line((m,31),(m,31),9,iron)
        p.line((m,32),(m,32),3,(109,100,71))
        p.line((m,1),(m,10),4,iron)
        p.line((m,54),(m,62),4,iron)


def window(p,version):
    frame=[(97,96,81),(117,111,91),(86,91,82),(71,73,62),(122,116,97),(80,78,67),(58,63,55)][version]
    w,h=p.w,p.h
    def glass(u,v,x,y):
        a=noise(x*.13+7*version,y*.09)
        b=noise(x*.032,y*.028)
        k=6*a+7*b+20*(v-.3)-19*exp(-min(u,1-u,v,1-v)/.07)
        k+=9*noise(floor(u*2),floor(v*3)+version*4)
        if .32< u-v*.35 <.54: k+=5
        return add((44,53,59),k)
    p.fill(glass)
    broken=[[(0,1)],[(1,1),(1,2),(0,0)],[],[(0,1),(0,2),(1,0),(1,1),(1,2)],[(0,0),(1,2)],[(1,0),(0,2)],[(1,1),(0,0),(1,2)]][version]
    for col,row in broken:
        x,y=w*(col+.5)/2,h*(row+.5)/3
        pts=[]
        for step in range(16):
            a=step*pi/8
            r=rng.uniform(.42,1.) if step%2 else rng.uniform(.96,1.28)
            pts.append((x+r*w*.233*cos(a),y+r*h*.149*sin(a)))
        p.path(pts,1.3,(115,122,117))
        p.poly(pts,(15,17,18))
        for i in (0,4,10):
            p.line((x,y),pts[i],1,(12,15,16))
    for x in [0,w//2,w-1]:
        p.rect(x-5,0,10,h,(22,23,20),.84)
        p.rect(x-3,0,6,h,frame)
        p.rect(x-3,0,1,h,add(frame,36))
        p.rect(x+2,0,1,h,dark(frame,.61))
    for y in [0,h/3,h*2/3,h-1]:
        p.rect(0,y-4,w,7,(24,25,23),.9)
        p.rect(0,y-1,w,3,frame)
        p.rect(0,y+1,w,1,add(frame,36))
    for i in range(45):
        x=rng.choice([0,1,w//2-2,w//2,w-2])
        y=rng.randrange(h)
        p.line((x,y),(x+1,y+rng.randrange(6)),.85,(53,44,34),.63)
    if version==6:
        for x in range(5,w,13):
            p.line((x,0),(x,h),5,(20,25,23))
            p.line((x-1,0),(x-1,h),1.25,(73,76,64))
            for y in (27,139):
                p.ellipse(x+6.5,y,6,12,2.7,(23,29,26))
                p.rect(x-3,y-3,7,6,(36,41,35))
        for y in (13,44,123,155):
            p.line((0,y),(w,y),5,(24,29,26))
            p.line((0,y+2),(w,y+2),1.35,(87,88,72))


def joinery(p,side):
    def oak(u,v,x,y):
        grain = noise(x*.96+sin(y*.081)*.24,y*.069)+.7*noise(x*.23,y*.023)
        a = 8*grain+12*cloud(x*.039,y*.041)-22*exp(-v/.19)
        depth=min(x,p.w-1-x,y,p.h-1-y)
        if depth<3: a-=24
        for bot,top in ((13,57),(68,91),(102,192)):
            d=min(x-13,p.w-x-14,y-bot,top-y)
            if d<=-4: continue
            a+={-3:-18,-2:-23,-1:12,0:28,1:18,2:-25,3:-36,4:-25,5:-3,6:10,
                7:16,8:21,9:-11,10:-10,11:-8}.get(d,-5)
            if d>=10: a+=10*v-7
        scorch = soot(u*.23,v*.33,.22 if side else .06,.047,.132,.18)
        return mix(add((61,70,54),a),(29,26,21),scorch*.93)
    p.fill(oak)
    for i in range(148):
        x,y=rng.randrange(p.w),rng.randrange(p.h)
        p.line((x,y),(x+rng.uniform(-1,1),y+rng.uniform(.3,9)),rng.uniform(.35,1.4),
               rng.choice([(134,108,73),(43,33,24),(31,32,26)]),rng.uniform(.18,.64))
    for y in (7,62,96,198):
        for x in [6,p.w-7]:
            p.line((x,y),(x,y),3.6,(24,26,22))
            p.line((x,y+1),(x,y+1),1.65,(128,107,74))
    x,y=(19 if side else p.w-20),81
    p.ellipse(x+1,y-2,7,8.5,4,(22,23,19))
    p.ellipse(x,y,7,8.5,3.3,(140,100,58))
    p.ellipse(x,y,6.7,8.3,1.3,(192,153,96),1,.32,2.55)
    p.line((x,y+7),(x,y+11),6,(121,85,49))
    p.line((x,y+8),(x,y+11),2.4,(184,147,90))


def details():
    for i in range(6):
        window(Patch('pane'+str(i),304+120*i,656,120,136),i)
    window(Patch('grille',304,792,112,176),6)
    for i in (0,1):
        joinery(Patch('oak'+str(i),416+116*i,792,116,216),i)
    p=Patch('fan',648,792,240,88)
    p.fill(lambda u,v,x,y:add((29,34,34),7*noise(x*.05,y*.06)))
    for i in range(1,12):
        a=i*pi/12
        for offset,w,c in [(0,6,(19,23,21)),(-1,3,(90,88,69))]:
            p.line((116+offset,0),(116+offset+116*cos(a),80*sin(a)),w,c)
    for s in (.32,.71,.96):
        p.ellipse(116,0,116*s,80*s,7,(27,28,23))
        p.ellipse(116,1,116*s,80*s,3,(102,93,72))
    p=Patch('shutter',888,792,64,184)
    def slat(u,v,x,y):
        a=5*noise(x*.4,y*.08)+6*noise(x*.23,y*.041)
        if min(x,p.w-1-x)<6 or min(y,p.h-y,abs(y-76))<8:
            a += 6 if min(x,p.w-1-x)>1 else -14
        else:
            a+= (y%7)*6-22
            if y%7==0: a-=25
        return add((96,100,88),a)
    p.fill(slat)
    for y in (17,152):
        p.rect(0,y,22,4,(50,51,46))
        p.rect(4,y,3,3,(96,81,60))
    for i in (0,1):
        def plank(u,v,x,y):
            base=(138,119,95) if not i else (111,102,87)
            a=10*noise(x*.041,y*.61+.67*sin(x*.036))+12*cloud(x*.02,y*.22)
            a += -20*exp(-min(u,1-u)/.08)
            if y==30: a+=26
            if y<3: a-=22
            return add(base,a)
        p=Patch('board'+str(i),648,880+40*i,240,40).fill(plank)
        for x in (18,212):
            for y in (7,23):
                p.line((x+2,y-1),(x+1,y-1),6,(65,52,41),.65)
                p.line((x,y),(x,y),4,(32,31,28))
        for x,sgn in [(0,1),(232,-1)]:
            for j in range(4):
                y=rng.randrange(32)
                p.line((x,y),(x+sgn*rng.randrange(6,48),y+rng.uniform(-3,3)),1,(54,44,36),.64)
    def stack(u,v,x,y):
        j=v*6.5
        i=u*3+(floor(j)%2)*.5
        a=6*noise(floor(i),floor(j))+11*cloud(x*.11,y*.09)
        a-=26*max(sat(1-fracdist(i)*28),sat(1-fracdist(j)*13))
        a-=34*(v**3+exp(-v/.123))*(1+.59*noise(15*u,v*3))
        return add((181,159,131),a)
    Patch('stack',0,880,144,84).fill(stack)
    def coping(u,v,x,y):
        a=14*cloud(x*.08,y*.13)+6*noise(x*.6,y*.58)
        for i in (-1,0,1):
            dist=hypot((u-.5)*.176-i*.052,(v-.5)*.114)
            a-=66*exp(-dist/.022)
        return add((178,162,138),a)
    Patch('coping',0,964,144,60).fill(coping)
    def limestone(u,v,x,y):
        a=12*cloud(u*9,v*3)+6*noise(x*.6,y*.6)-17*wear(u,v*.3)
        a-=23*sat(1-fracdist(u*4.1+.32)*45)
        a-=20*exp(-min(v,1-v)/.072)
        return add((212,201,176),a)
    Patch('ashlar',304,504,248,80).fill(limestone)
    def trim(name,x,y,w,h,base,amp=1):
        def fn(u,v,i,j):
            a=amp*(12*cloud(u*6,v*4)+7*noise(i*.43,j*.56)-15*exp(-v/.16))
            a-=amp*10*exp(-min(1-u,u)/.071)
            return add(base,a)
        Patch(name,x,y,w,h).fill(fn)
    trim('light',144,880,160,48,(209,199,174),1.18)
    trim('shade',144,928,160,48,(157,146,128))
    trim('slate',144,976,160,48,(111,122,131))
    trim('steel',304,968,112,56,(43,49,45),.55)
    trim('rim',648,960,120,64,(149,157,160))
    trim('ceramic',768,960,120,64,(90,64,51))
    trim('reveal',888,976,64,48,(122,111,92))
    trim('pitch',952,792,72,56,(18,18,19),.23)
    trim('sash',952,848,72,56,(96,95,81))
    trim('burnt',952,904,72,56,(75,67,58))
    trim('base',952,960,72,64,(142,134,118))


def atlas():
    chips(Patch('face',0,0,552,504).fill(stone_wall(True)))
    Patch('side',0,504,304,376).fill(stone_wall(False))
    Patch('flat',552,0,472,400).fill(metal_roof(True))
    Patch('slope',552,400,472,184).fill(metal_roof(False))
    def backing(u,v,x,y):
        t=sat((.112-abs(u%.5-.25))/.022)*sat((v-.43)*18)
        return add(mix((156,146,127),(63,65,61),t),6*noise(x*.08,y*.1)-18*exp(-v/.21))
    rosettes(Patch('railing',304,584,720,72).fill(backing))
    details()
    for p in islands.values():
        p.bleed()
    # Convert painted sRGB values to scene-linear channels before Blender encodes the JPEG.
    lut = [i/3294.6 if i<=10 else ((i/255+.055)/1.055)**2.4 for i in range(256)]
    buf=array('f',[1.])*(N*N*4)
    for k in range(3):
        buf[k::4]=array('f',(lut[v] for v in pixels[k::3]))
    im=bpy.data.images.new('Limestone and zinc',width=N,height=N,float_buffer=True,alpha=False)
    im.pixels.foreach_set(buf)
    im.update()
    sc=bpy.context.scene
    sc.view_settings.view_transform='Standard'
    sc.render.image_settings.file_format='JPEG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.image_settings.quality=88
    tmp=HERE/'.facade_atlas.jpg'
    im.save_render(str(tmp),scene=sc)
    bpy.data.images.remove(im)
    im=bpy.data.images.load(str(tmp))
    im.name='Paris patina'
    im.pack()
    tmp.unlink()
    return im


def materials(im):
    for name in MATS:
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        bs=m.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value={'Stone':.92,'Iron':.88,'Trim':.90,'Dark':.91,'Zinc':.89}[name]
        bs.inputs['Metallic'].default_value=0
        nd=m.node_tree.nodes.new('ShaderNodeTexImage')
        nd.image=im
        nd.location=(-390,320)
        m.node_tree.links.new(nd.outputs['Color'],bs.inputs['Base Color'])


# Model coordinates below are (x, depth from street, z) in tiles. Convert to
# Blender coordinates only when committing a vertex to a part.
DEFAULT_UV=[(0,0),(1,0),(1,1),(0,1)]
ZINC={'slope','flat','slate','rim'}
WOOD={'oak0','oak1','shutter','board0','board1','sash','burnt'}
DARK={'pitch','fan','grille'}|{'pane'+str(i) for i in range(6)}


def shader(key):
    if key in ZINC: return 'Zinc'
    if key in WOOD: return 'Trim'
    if key in DARK: return 'Dark'
    if key in {'railing','steel'}: return 'Iron'
    return 'Stone'


class Part:
    def __init__(self,name):
        self.name=name
        self.points={}
        self.faces=[]
        self.uvs=[]
        self.slots=[]
        self.ids=[]

    def face(self,pts,tex='light',uv=None,mat=None,reverse=False):
        if uv is None:
            uv=DEFAULT_UV[:len(pts)]
        assert len(uv)==len(pts), (tex,pts)
        ids=[]
        for x,d,z in pts:
            key=(round(x,8),round(d-1,8),round(z,8))
            ids.append(self.points.setdefault(key,len(self.points)))
        assert len(set(ids))==len(pts), (tex,pts)
        self.faces.append(ids[::-1] if reverse else ids)
        self.uvs.extend(islands[tex].uv(*p) for p in (uv[::-1] if reverse else uv))
        material=mat or shader(tex)
        if material not in self.slots:
            self.slots.append(material)
        self.ids.append(self.slots.index(material))

    def front(self,a,b,d,s,t,tex,uv=None,mat=None):
        self.face([(a,d,s),(b,d,s),(b,d,t),(a,d,t)],tex,uv,mat)

    def box(self,a,b,f,k,s,t,tex='light',sides='BFTLRK',other=None,mat=None):
        # B bottom, F street, T top, L/R ends, K towards courtyard.
        assert b>a and k>f and t>s, (a,b,f,k,s,t)
        ot=other or tex
        mat=mat or shader(tex)
        low=[(a,f,s),(b,f,s),(b,k,s),(a,k,s)]
        high=[(x,d,t) for x,d,z in low]
        for i,label in enumerate('FRKL'):
            if label in sides:
                j=(i+1)%4
                self.face([low[i],low[j],high[j],high[i]],tex if i==0 else ot,mat=mat)
        if 'T' in sides: self.face(high,ot,mat=mat)
        if 'B' in sides: self.face(low,ot,mat=mat,reverse=True)

    def profile(self,a,b,path,tex,cap='light',mat=None):
        # An extruded cornice or moulding. Traverse from soffit out, up, then back.
        for i,((d0,z0),(d1,z1)) in enumerate(zip(path,path[1:])):
            label=tex if isinstance(tex,str) else tex[i]
            if label:
                self.face([(a,d0,z0),(b,d0,z0),(b,d1,z1),(a,d1,z1)],label,mat=mat)
        if cap:
            f=min(d for d,z in path)
            s=min(z for d,z in path)
            w=max(d for d,z in path)-f
            h=max(z for d,z in path)-s
            for x in (a,b):
                self.face([(x,d,z) for d,z in path],cap,[((d-f)/w,(z-s)/h) for d,z in path],mat,reverse=x==b)

    def commit(self,root):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(list(self.points),[],self.faces)
        for name in self.slots:
            mesh.materials.append(bpy.data.materials[name])
        mesh.polygons.foreach_set('material_index',self.ids)
        uv=mesh.uv_layers.new(name='Atlas')
        uv.uv.foreach_set('vector',array('f',(c for p in self.uvs for c in p)))
        mesh.update()
        assert not mesh.validate(verbose=True), self.name
        ob=bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(ob)
        ob.parent=root
        print(self.name, sum(len(face)-2 for face in self.faces), 'triangles', flush=True)
        return ob


walls,roof,iron,door=[Part(name) for name in PARTS]


def wallface(pts):
    walls.face([(x,.08,z) for x,z in pts],'face',[((x+1)*.5,z/1.90) for x,z in pts])


def band(a,b,s,t):
    wallface([(a,s),(b,s),(b,t),(a,t)])


def shell():
    # The side polygons end on the three zinc planes, with flush limestone coping.
    side=[(.08,0),(2,0),(2,2.50),(.38,2.50),(.20,2.36),(.08,1.90)]
    for x in [-1,1]:
        walls.face([(x,d,z) for d,z in side],'side',[(d/2,z/2.5) for d,z in side],reverse=x<0)
    walls.face([(1,2,0),(-1,2,0),(-1,2,2.47),(1,2,2.47)],'side')
    walls.face([(1,2,2.47),(-1,2,2.47),(-1,2,2.5),(1,2,2.5)],'ashlar')
    # Keep the underside separate from the dark passage floor.
    for a,b,f in [(-1,-.18,.08),(-.18,.18,.348),(.18,1,.08)]:
        walls.face([(a,f,0),(a,2,0),(b,2,0),(b,f,0)],'base')
    walls.face([(-.18,.08,0),(.18,.08,0),(.18,.124,0),(-.18,.124,0)],'base')
    for a,b in [(-1,-.18),(.18,1)]:
        band(a,b,0,.08)
        band(a,b,.38,.45)
        x=-.75 if b<0 else .75
        band(a,x-.1,.08,.38)
        band(x+.1,b,.08,.38)
    prev=.45
    for s,t in LEVELS:
        band(-1,1,prev,s)
        for a,b in zip([-1]+[x+.1 for x in BAYS],[x-.1 for x in BAYS]+[1]):
            band(a,b,s,t)
        prev=t
    band(-1,1,prev,1.9)
    # Stone boundary strips on the front, flush faces on the lot line.
    for a,b in [(-1,-.96),(.96,1)]:
        walls.box(a,b,.068,.080,0,1.80,'light','FLR')
    for a,b in [(-1,-.18),(.18,1)]:
        walls.box(a,b,.058,.080,0,.04,'base','BFTLR')
    walls.profile(-1,1,[(.08,.44),(.064,.44),(.05,.449),(.05,.47),(.08,.47)],
                  ['shade','light','ashlar','light'])
    walls.box(-1,1,.061,.08,1.712,1.73,'ashlar','BFTLR')
    walls.profile(-1,1,[(.08,1.80),(.053,1.80),(.053,1.817),(.034,1.832),
                         (.034,1.847),(.005,1.847),(0,1.857),(0,1.90),(.08,1.90)],
                  ['shade','ashlar','light','shade','shade','light','ashlar','ashlar'])
    for i in range(20):
        x=-.95+i*.1
        walls.box(x-.018,x+.018,.041,.08,1.767,1.803,'light','BFLR')


def opening(part,x,w,s,t,d,k,glass,returns=('light','shade','reveal','shade')):
    # Street-facing surface is absent here. Four returns meet the inset glazing.
    a,b=x-w*.5,x+w*.5
    part.front(a,b,k,s,t,glass)
    ring=[(a,s),(b,s),(b,t),(a,t)]
    for i,(u,v) in enumerate(ring):
        m,n=ring[(i+1)%4]
        part.face([(u,d,v),(m,d,n),(m,k,n),(u,k,v)],returns[i])


def surround(x,s,t,width=.1):
    # Three front strips share their corners. The inside edge meets the reveal.
    a,b=x-width,x+width
    for m,n in [(a-.025,a),(b,b+.025)]:
        walls.box(m,n,.067,.08,s,t,'light','FLR')
    walls.box(a-.025,b+.025,.067,.08,t,t+.025,'light','FLRT')
    walls.face([(a,.067,t),(a,.08,t),(b,.08,t),(b,.067,t)],'shade')
    walls.box(a-.04,b+.04,.045,.08,s-.019,s,'ashlar','BFTLR',other='light')


def boarded(x,z,angle,width,h,d,index):
    # Slightly out-of-square planks casting true shadows across the glass.
    a=radians(angle)
    pts=[]
    for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]:
        pts.append((x+u*width*.5*cos(a)-v*h*.5*sin(a),d,z+u*width*.5*sin(a)+v*h*.5*cos(a)))
    walls.face(pts,'board'+str(index))
    for i in range(4):
        u,v=pts[i],pts[(i+1)%4]
        walls.face([v,u,(u[0],d+.009,u[2]),(v[0],d+.009,v[2])],'burnt')
    walls.face([(xx,dd+.009,zz) for xx,dd,zz in pts],'burnt',reverse=True)


def fenestration():
    variants=[[1,2,0,3],[2,0,4,1],[4,3,2,0],[0,1,2,4]]
    open_shutters={(0,1),(0,3),(1,0),(2,2),(3,0),(3,3)}
    for level,(s,t) in enumerate(LEVELS):
        for n,x in enumerate(BAYS):
            opening(walls,x,.2,s,t,.08,.11,'pane'+str(variants[level][n]))
            surround(x,s,t)
            walls.box(x-.0045,x+.0045,.098,.11,s,t,'sash','FLR')
            if level==1:
                walls.profile(x-.149,x+.149,[(.08,1.092),(.059,1.092),(.041,1.106),(.041,1.115),(.08,1.115)],
                              ['shade','light','ashlar','light'])
                for off in (-.112,.112):
                    walls.box(x+off-.014,x+off+.014,.049,.067,1.058,1.095,'light','BFLR')
            if level in (0,2):
                claveau(x,t,.013,.021,.034,.052,.078)
            if (level,n) in open_shutters:
                for sign in (-1,1):
                    cx=x+.165*sign
                    walls.box(cx-.035,cx+.035,.057,.079,s+.004,t-.004,'shutter','BFTLR',other='burnt')
    for x in [-.75,.75]:
        opening(walls,x,.2,.08,.38,.08,.11,'grille')
        surround(x,.08,.38)
    for i,(z,a) in enumerate([(.121,-5),(.181,2),(.255,-9),(.321,-2),(.216,41)]):
        boarded(.75,z,a,.302 if i==4 else .249,.045,.043 if i==4 else .056,i%2)
    for x,z,angles in [(-.25,1.27,[-9,3,11]),(.75,.62,[5,19])]:
        for i,a in enumerate(angles):
            boarded(x,z+.057*(i-(len(angles)-1)/2),a,.236,.037,.05-i*.009,i%2)


def balconies():
    for z in (.80,1.44):
        walls.box(-1,1,.01,.08,z-.03,z,'ashlar','BFTLR',other='light')
        for x in BAYS:
            for off in (-.151,.151):
                cx=x+off
                walls.profile(cx-.023,cx+.023,[(.08,z-.098),(.061,z-.098),(.027,z-.049),
                                                (.027,z-.03),(.08,z-.03)],['shade','light','ashlar',None])
        # One closed iron panel, with a single central UV seam, and a solid handrail.
        iron.box(-1,1,.01,.016,z,z+.082,'steel','LRK')
        for x in (-1,0):
            iron.front(x,x+1,.01,z,z+.082,'railing')
        iron.box(-1,1,.006,.021,z+.082,z+.09,'steel')


def claveau(x,z,r0,r1,h,d,k):
    pts=[(x-r0,d,z),(x+r0,d,z),(x+r1,d,z+h),(x-r1,d,z+h)]
    walls.face(pts,'light')
    for a,b in zip(pts,pts[1:]+pts[:1]):
        walls.face([b,a,(a[0],k,a[2]),(b[0],k,b[2])],'shade' if a[2]==b[2]==z else 'light')


def entrance():
    # Cut the segmental arch into the facade and return it to the fanlight.
    n=12
    def arch(i,r,h):
        angle=pi*(1-i/n)
        return r*cos(angle),.30+h*sin(angle)
    def pt(pair,d):
        return (pair[0],d,pair[1])
    for i in range(n):
        a,b=[arch(j,.18,.12) for j in (i,i+1)]
        wallface([a,b,(b[0],.45),(a[0],.45)])
        walls.face([pt(a,.051),pt(a,.122),pt(b,.122),pt(b,.051)],'shade')
        # Radial voussoirs and a recessed moulding along the intrados.
        r,s=[arch(j,.192,.129) for j in (i,i+1)]
        u,v=[arch(j,.224,.151) for j in (i,i+1)]
        walls.face([pt(a,.051),pt(b,.051),pt(s,.041),pt(r,.041)],'light')
        walls.face([pt(r,.041),pt(s,.041),pt(v,.041),pt(u,.041)],'light' if i%3 else 'ashlar')
        walls.face([pt(u,.041),pt(v,.041),pt(v,.08),pt(u,.08)],'shade')
        if 0<i<n and i!=n//2:
            walls.face([pt(arch(i-.043,.192,.129),.0408),pt(arch(i+.043,.192,.129),.0408),
                        pt(arch(i+.043,.224,.151),.0408),pt(arch(i-.043,.224,.151),.0408)],'reveal')
    fan=[arch(j,.18,.12) for j in range(n+1)]
    walls.face([pt(q,.122) for q in fan],'fan',[(x/.36+.5,(z-.30)/.12) for x,z in fan],reverse=True)
    for sign in (-1,1):
        a,b=sorted((.18*sign,.224*sign))
        walls.box(a,b,.051,.08,0,.30,'ashlar','FLR',other='shade')
        x=.207*sign
        walls.box(x-.012,x+.012,.041,.051,.045,.282,'light','FLR')
        for z,h in [(0,.054),(.278,.022)]:
            x=.207*sign
            walls.box(x-.029,x+.029,.032,.08,z,z+h,'base' if z==0 else 'light','FTBLR')
        x=.18*sign
        walls.face([(x,.08,0),(x,.124,0),(x,.124,.3),(x,.08,.3)],'reveal',reverse=sign>0)
    # Projecting, stepped key at the centre of the arch.
    claveau(0,.408,.021,.034,.058,.024,.064)
    claveau(0,.418,.013,.022,.042,.016,.024)
    walls.box(-.036,.036,.013,.050,.456,.470,'light','BFTLR')
    # The dark vestibule is capped even where the moving leaf exposes it.
    opening(walls,0,.36,0,.30,.124,.348,'pitch',['pitch']*4)
    door.box(-.18,.18,.094,.138,.291,.304,'burnt')
    for side in (0,1):
        hinge=.18 if side else -.18
        angle=radians(-29 if side else 0)
        def leaf(u,v,z):
            return (hinge+u*cos(angle)-v*sin(angle),.124+u*sin(angle)+v*cos(angle),z)
        a,b=(-.18,0) if side else (0,.18)
        tex='oak'+str(side)
        for v in (0,.012):
            door.face([leaf(u,v,z) for u,z in [(a,.001),(b,.001),(b,.299),(a,.299)]],
                      tex,reverse=v>0)
        # Raised fielded panels follow the same UVs as the painted mouldings.
        def oak_point(q,v):
            return leaf(a+q[0]*.18,v,.001+q[1]*.298)
        for bottom,top in ((13,57),(68,91),(102,192)):
            def rect(inset):
                u=(13+inset)/107
                l=(bottom+inset)/207
                h=(top-inset)/207
                return [(u,l),(1-u,l),(1-u,h),(u,h)]
            outer,inner=rect(0),rect(6)
            door.face([oak_point(q,-.006) for q in inner],tex,inner)
            for i in range(4):
                uv=[outer[i-1],outer[i],inner[i],inner[i-1]]
                door.face([oak_point(q,v) for q,v in zip(uv,(0,0,-.006,-.006))],tex,uv)
        for u in (a,b):
            door.face([leaf(u,v,z) for v,z in [(0,.001),(.012,.001),(.012,.299),(0,.299)]],
                      'burnt',reverse=u==a)
        for z in (.001,.299):
            door.face([leaf(u,v,z) for u,v in [(a,0),(b,0),(b,.012),(a,.012)]],'burnt',reverse=z<.1)


def slope_depth(z):
    return .08+.12*(z-1.90)/.46


def dormer(x):
    f=.106
    opening(roof,x,.10,2.,2.24,f,.119,'pane2')
    for sign in (-1,1):
        a,b=sorted([x+sign*.05,x+sign*.075])
        roof.front(a,b,f,2.,2.24,'light')
        m=x+sign*.075
        roof.face([(m,f,2.),(m,slope_depth(2.),2.),(m,slope_depth(2.24),2.24),(m,f,2.24)],
                  'slate',reverse=sign<0)
    roof.box(x-.088,x+.088,.083,.117,1.979,2.,'light','BFTLR')
    roof.box(x-.084,x+.084,.094,.181,2.24,2.261,'ashlar','BFTLR',other='light')
    roof.face([(x-.084,.103,2.261),(x+.084,.103,2.261),(x,.103,2.314)],'light')
    for sign in (-1,1):
        a=x+sign*.084
        roof.face([(a,.103,2.261),(a,.193,2.261),(x,.193,2.314),(x,.103,2.314)],'slate',reverse=sign<0)
        # Zinc hood with a rolled edge on the rake and a narrow, shaded soffit.
        end=x+.103*sign
        low=[(end,.082,2.249),(end,.20,2.249),(x,.20,2.314),(x,.082,2.314)]
        high=[(u,d,z+.016) for u,d,z in low]
        roof.face(high,'slate',reverse=sign<0)
        roof.face(low,'slate',reverse=sign>0)
        roof.face([low[0],low[3],high[3],high[0]],'rim',reverse=sign>0)
        roof.face([low[1],low[0],high[0],high[1]],'rim',reverse=sign>0)


def mansard():
    # The bottom field is cut around each dormer. Keep a continuous UV projection.
    def zinc(a,b,s,t):
        roof.face([(a,slope_depth(s),s),(b,slope_depth(s),s),(b,slope_depth(t),t),(a,slope_depth(t),t)],
                  'slope',[((x+1)*.5,(z-1.90)/.46*.676) for x,z in [(a,s),(b,s),(b,t),(a,t)]])
    zinc(-1,1,1.90,2.)
    zinc(-1,1,2.24,2.36)
    for a,b in zip([-1]+[x+.075 for x in BAYS],[x-.075 for x in BAYS]+[1]):
        zinc(a,b,2.,2.24)
    roof.face([(-1,.2,2.36),(1,.2,2.36),(1,.38,2.5),(-1,.38,2.5)],'slope',
              [(0,.676),(1,.676),(1,1),(0,1)])
    roof.profile(-1,1,[(.198,2.349),(.191,2.354),(.19,2.364),(.197,2.371),(.215,2.371)],
                 ['slate','slate','rim','slate'],'slate')
    roof.face([(-1,.38,2.5),(1,.38,2.5),(1,2,2.5),(-1,2,2.5)],'flat')
    for x in BAYS:
        dormer(x)
    for x in STACKS:
        roof.box(x-.094,x+.094,1.139,1.261,2.50,2.521,'slate','FTLRK')
        roof.box(x-.08,x+.08,1.15,1.25,2.521,2.695,'stack','FLRK')
        roof.box(x-.088,x+.088,1.143,1.257,2.695,2.72,'ashlar','BFTLRK',other='coping')
        for j in (-1,0,1):
            pot(x+.052*j)


def pot(x):
    count=6
    def ring(r,z):
        return [(x+r*cos(2*pi*k/count),1.20+r*sin(2*pi*k/count),z) for k in range(count)]
    # Flared clay lip with a black, capped bore.
    bands=[ring(.018,2.72),ring(.016,2.778),ring(.021,2.784),ring(.021,2.80)]
    for low,high in zip(bands,bands[1:]):
        for i in range(count):
            j=(i+1)%count
            roof.face([low[i],low[j],high[j],high[i]],'ceramic',mat='Stone')
    lip=ring(.014,2.80)
    for i in range(count):
        j=(i+1)%count
        roof.face([bands[-1][i],bands[-1][j],lip[j],lip[i]],'ceramic',mat='Stone')
    roof.face(lip,'pitch',[(.5+.48*cos(k*pi/3),.5+.48*sin(k*pi/3)) for k in range(6)])


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print('Painting paired casements, zinc and ashlar...',flush=True)
    materials(atlas())
    root=bpy.data.objects.new(ROOT,None)
    bpy.context.collection.objects.link(root)
    shell()
    entrance()
    fenestration()
    balconies()
    mansard()
    for p in (walls,roof,iron,door):
        p.commit(root)
    print('TOTAL',sum(len(f)-2 for p in (walls,roof,iron,door) for f in p.faces),flush=True)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(OUT),export_format='GLB',export_apply=True,
        export_yup=True,export_animations=False,export_lights=False,export_cameras=False,
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_keep_originals=False,export_materials='EXPORT',export_texcoords=True,
        export_vertex_color='NONE',export_extras=False,export_skins=False,export_morph=False)


def preview(elevation=50,azimuth=-23,quality=8,scale=100,output='preview.png'):
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='CPU'
    sc.cycles.samples=quality
    sc.cycles.max_bounces=4
    sc.cycles.diffuse_bounces=2
    sc.cycles.use_denoising=True
    sc.render.resolution_x=1200
    sc.render.resolution_y=1500
    sc.render.resolution_percentage=scale
    sc.render.film_transparent=False
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.view_settings.view_transform='Standard'
    sc.world=bpy.data.worlds.new('Overcast')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.79,.87,1.,1.)
    bg.inputs[1].default_value=.50
    pts=[ob.matrix_world@v.co for ob in sc.objects if ob.type=='MESH' for v in ob.data.vertices]
    def aim(o,target):
        o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
    def light(pos,energy,size,c):
        bpy.ops.object.light_add(type='AREA',location=pos)
        obj=bpy.context.object
        obj.data.energy=energy
        obj.data.shape='DISK'
        obj.data.size=size
        obj.data.color=c
        aim(obj,(0,0,1.2))
    light((3.6,-4.6,6.4),585,4.8,(1.,.92,.81))
    light((-4,-3,4),130,5,(.80,.88,1.))
    # A quiet asphalt surface for the inspection image only.
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.001))
    mat=bpy.data.materials.new('Preview pavement')
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.97
    coord=nodes.new('ShaderNodeTexCoord')
    noise_node=nodes.new('ShaderNodeTexNoise')
    link(coord.outputs['Object'],noise_node.inputs['Vector'])
    noise_node.inputs['Scale'].default_value=4
    noise_node.inputs['Detail'].default_value=7
    noise_node.inputs['Roughness'].default_value=.79
    fine=nodes.new('ShaderNodeTexNoise')
    link(coord.outputs['Object'],fine.inputs['Vector'])
    fine.inputs['Scale'].default_value=162
    fine.inputs['Detail'].default_value=2
    mixnode=nodes.new('ShaderNodeMixRGB')
    mixnode.inputs[0].default_value=.48
    link(noise_node.outputs['Fac'],mixnode.inputs[1])
    link(fine.outputs['Fac'],mixnode.inputs[2])
    ramp=nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(.029,.032,.035,1)
    ramp.color_ramp.elements[1].color=(.154,.16,.17,1)
    link(mixnode.outputs[0],ramp.inputs[0])
    ao=nodes.new('ShaderNodeAmbientOcclusion')
    ao.inputs['Distance'].default_value=.32
    ao.samples=3
    link(ramp.outputs[0],ao.inputs['Color'])
    link(ao.outputs['Color'],bs.inputs['Base Color'])
    bpy.context.object.data.materials.append(mat)
    el,az=radians(elevation),radians(azimuth)
    direction=Vector((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    bpy.ops.object.camera_add(location=direction*12)
    cam=bpy.context.object
    aim(cam,(0,0,0))
    cam.data.type='ORTHO'
    rot=cam.rotation_euler.to_matrix()
    right,up=rot@Vector((1,0,0)),rot@Vector((0,1,0))
    def bounds(axis):
        projs=[axis.dot(p) for p in pts]
        return (max(projs)+min(projs))*.5,max(projs)-min(projs)
    cx,w=bounds(right)
    cy,h=bounds(up)
    cam.location+=right*cx+up*cy
    cam.data.ortho_scale=max(w*sc.render.resolution_y/sc.render.resolution_x,h)*1.125
    sc.camera=cam
    sc.render.filepath=str(HERE/output)
    bpy.ops.render.render(write_still=True)


def load_asset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(OUT))
    bpy.context.view_layer.update()


def glb_data():
    data=OUT.read_bytes()
    magic,ver,size,n,kind=struct.unpack_from('<4sIII4s',data)
    assert (magic,ver,size,kind)==(b'glTF',2,len(data),b'JSON')
    header=json.loads(data[20:20+n])
    binary=data[20+n:]
    assert struct.unpack_from('<I4s',binary)==(len(binary)-8,b'BIN\0')
    return header,binary


def share_texture():
    # Blender may write equivalent texture descriptors per material, all pointing
    # to a single embedded JPEG. Intern these in the JSON chunk as well.
    doc,binary=glb_data()
    descriptors=doc['textures']
    assert all(t==descriptors[0] for t in descriptors)
    doc['textures']=descriptors[:1]
    for m in doc['materials']:
        m['pbrMetallicRoughness']['baseColorTexture']['index']=0
    raw=json.dumps(doc,separators=(',',':')).encode()
    raw+=b' '*(-len(raw)%4)
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(raw)+len(binary),len(raw),b'JSON')
    OUT.write_bytes(header+raw+binary)


def inspect_container():
    doc,binchunk=glb_data()
    assert not any(doc.get(k) for k in ('animations','cameras','skins'))
    assert len(doc['nodes'])==5 and len(doc['meshes'])==4
    assert len(doc['images'])==len(doc['textures'])==1
    assert doc['textures'][0]['source']==0
    assert len(doc['materials'])==5
    for m in doc['materials']:
        pbr=m['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index']==0
        assert pbr['metallicFactor']==0 and .85<=pbr['roughnessFactor']<=.95
        assert 'normalTexture' not in m and 'metallicRoughnessTexture' not in pbr
        assert m.get('alphaMode','OPAQUE')=='OPAQUE'
    for im in doc['images']:
        assert 'bufferView' in im and 'uri' not in im
        assert im['mimeType']=='image/jpeg'
        view=doc['bufferViews'][im['bufferView']]
        off=8+view.get('byteOffset',0)
        jpg=binchunk[off:off+view['byteLength']]
        assert jpg[:2]==b'\xff\xd8' and jpg[-2:]==b'\xff\xd9'
        print('JPEG embedded, bufferView',im['bufferView'],len(jpg),'bytes, no uri',flush=True)
    # Confirm Y-up bounds in glTF before Blender converts to Z-up.
    xyz=[doc['accessors'][pr['attributes']['POSITION']] for me in doc['meshes'] for pr in me['primitives']]
    for i,(a,b) in enumerate([(-1,1),(0,2.80),(-1,1)]):
        assert abs(min(v['min'][i] for v in xyz)-a)<1e-5
        assert abs(max(v['max'][i] for v in xyz)-b)<1e-5
    return len(jpg)


def verify_edges(points):
    # Check actual edges on the triangulated import. Each profile segment must
    # exist on BOTH lot lines, and each continuous ledge must run end to end.
    def clean(pt):
        return tuple(round(v,5) for v in pt)
    edges={}
    for name,verts in points.items():
        edges[name]=set()
        for edge in bpy.data.objects[name].data.edges:
            a,b=[clean(verts[i]) for i in edge.vertices]
            edges[name].update([(a,b),(b,a)])
    def require(name,a,b):
        assert (clean(a),clean(b)) in edges[name], (name,a,b)
    slope=[(.08,1.90),(.08+.12*.10/.46,2.),(.08+.12*.34/.46,2.24),(.20,2.36),(.38,2.50),(2.,2.50)]
    cornice=[(.08,1.8),(.053,1.80),(.053,1.817),(.034,1.832),(.034,1.847),
             (.005,1.847),(0,1.857),(0,1.90),(.08,1.90)]
    for x in (-1,1):
        for name,path in [('Roof',slope),('Walls',cornice)]:
            for a,b in zip(path,path[1:]):
                require(name,(x,*a),(x,*b))
        print('Party wall x =',x,'verified roof (depth,z)',slope,'cornice',cornice,flush=True)
    for name,d,z in [('Walls',0,1.90),('Walls',0,1.857),('Walls',.05,.47),
                     ('Roof',.20,2.36),('Roof',.38,2.50),('Roof',2,2.5)]:
        require(name,(-1,d,z),(1,d,z))
    for z in (.80,1.44):
        for h in (z-.03,z):
            require('Walls',(-1,.01,h),(1,.01,h))
        require('Ironwork',(-1,.006,z+.09),(1,.006,z+.09))
    for x in BAYS:
        for s,t in LEVELS:
            for z in (s,t):
                require('Walls',(x-.10,.11,z),(x+.10,.11,z))
        for z in (2.,2.24):
            require('Roof',(x-.05,.119,z),(x+.05,.119,z))
    for x in STACKS:
        require('Roof',(x-.08,1.15,2.521),(x+.08,1.15,2.521))
        for j in (-1,0,1):
            tip=(x+.052*j+.021,1.20,2.80)
            assert clean(tip) in {clean(p) for p in points['Roof']}


def test_shell(points):
    # Probe the shell from both sides, the street, the back, above and below.
    # Count only the near skin, so a hole cannot be masked by a far wall.
    from mathutils.bvhtree import BVHTree
    pts,faces=[],[]
    for name,coords in points.items():
        offset=len(pts)
        pts.extend(coords)
        faces.extend(tuple(i+offset for i in tri.vertices) for tri in bpy.data.objects[name].data.loop_triangles)
    tree=BVHTree.FromPolygons(pts,faces,all_triangles=True)
    def probe(origin,vec,least,most):
        hit=tree.ray_cast(origin,vec)[3]
        assert hit is not None and least-1e-5<=hit<=most+1e-5,(origin,vec,hit)
    n=96
    for i in range(n):
        x=(i+.432)*2/n-1
        for j in range(n):
            u=(j+.771)/n
            d=.08+1.92*u
            height=min(1.90+(d-.08)*.46/.12,2.36+(d-.20)*.14/.18,2.5)
            probe((x,d,3.0),(0,0,-1),.2,3-height)
            probe((x,d,-.1),(0,0,1),.1,.1)
            probe((x,-1,1.90*u),(0,1,0),1.,1.349)
            probe((x,3,2.5*u),(0,-1,0),1.,1.)
            for side in (1,-1):
                probe((side*2,d,(x+1)*.5*height),(-side,0,0),1.,1.)
    print('Exterior coverage passed on',n*n*6,'rays',flush=True)


def verify():
    packed=inspect_container()
    load_asset()
    obs=bpy.context.scene.objects
    assert set(obs.keys())=={ROOT,*PARTS},list(obs.keys())
    root=obs[ROOT]
    assert root.parent is None and root.type=='EMPTY'
    assert all(abs(root.matrix_world[i][j]-(i==j))<1.e-6 for i in range(4) for j in range(4))
    points={}
    counts={}
    materials=set()
    images=set()
    print('Object | parent | triangles')
    print(ROOT,'| none | 0')
    for name in PARTS:
        ob=obs[name]
        assert ob.parent==root and ob.type=='MESH'
        me=ob.data
        me.calc_loop_triangles()
        assert len(me.uv_layers)==1
        assert all(f.area>1e-11 for f in me.polygons)
        counts[name]=len(me.loop_triangles)
        print(name,'|',ob.parent.name,'|',counts[name])
        points[name]=[tuple(ob.matrix_world@v.co+Vector((0,1,0))) for v in me.vertices]
        for m in me.materials:
            materials.add(m.name)
            images.update(node.image for node in m.node_tree.nodes if node.type=='TEX_IMAGE')
    assert materials==set(MATS),materials
    assert len(images)==1 and tuple(next(iter(images)).size)==(N,N)
    size=OUT.stat().st_size
    total=sum(counts.values())
    pts=[p for name in PARTS for p in points[name]]
    bounds=tuple(tuple(round(fn(col)-offset,6) for col,offset in zip(zip(*pts),(0,1,0))) for fn in (min,max))
    print('Triangles:',total,'Size:',size,'bytes')
    print('Blender bounds:',bounds,'Materials:',sorted(materials),flush=True)
    assert size<1500000 and total<=3000
    assert bounds==((-1,-1,0),(1,1,2.80)),bounds
    verify_edges(points)
    test_shell(points)
    note=f"""# Paris carriage entrance · facade-2-doors

The original modular facade was built in Blender {bpy.app.version_string}. All measurements below are from a fresh import of `{OUT.name}`.

| Object | Parent | Triangles |
| --- | --- | ---: |
| `{ROOT}` (empty) | None | 0 |
"""
    for name in PARTS:
        note+=f'| `{name}` | `{ROOT}` | {counts[name]:,} |\n'
    note+=f"""| **Total** | | **{total:,}** |

- The GLB is **{size:,} bytes** ({size/1024:.1f} KiB).
- Blender XYZ bounds are **{bounds[0]} to {bounds[1]}** in game tiles. The root transform is identity at the centre of the footprint at street level. The street faces −Y in Blender and +Z in the Y-up GLB.
- The materials are {', '.join('`'+m+'`' for m in MATS)}. All five use one UV set and one 1024 × 1024 base-colour JPEG ({packed:,} bytes, quality 88). The sole image has a `bufferView` and no `uri`. Roughness is 0.88–0.92 and metallic is zero.
- There are no cameras, lights or animations in the GLB. The overcast render uses the re-imported mesh, a 50° downward orthographic view from the street and a separate asphalt plane.

## Fit checks

Both lot lines at x = ±1 have the same checked roof section in (depth, height) coordinates. It runs from (0.08, 1.90) through (0.20, 2.36) and (0.38, 2.50) to (2.00, 2.50). The projecting cornice spans the full width at depths 0.00–0.08 and heights 1.80–1.90. The top outer edge is exactly at depth 0.00 and height 1.90. The slab tops are at 0.80 and 1.44, with rail tops at 0.89 and 1.53.

The import checks include both end profiles, horizontal edges, sixteen recessed upper openings, four dormers, two chimney positions and six pot tips. All 55,296 exterior coverage probes passed. The tests sample the outer shell, including the dark passage. Intersecting architectural details are separate surfaces within the four meshes.

## Representation and limits

The right leaf opens inward by 29°. The passage is capped in shadow. Window damage, the balcony scrollwork, grille bars and zinc seams are painted into the opaque atlas. The back coping is flush with the wall and roof. No requested deliverable was omitted.

## Rebuild and verify

Run from this directory.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_facade_2_doors.py
```

The script starts a second factory-startup Blender process to verify the binary, import it, write these notes and render `preview.png`. To repeat just the measurements on the existing GLB, append `-- check` to the command.
"""
    (HERE/'NOTES.md').write_text(note,encoding='utf-8')


if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if args and args[0] in ('inspect-render','check'):
        verify()
        if args[0]=='inspect-render':
            preview()
    else:
        build()
        share_texture()
        print('Starting a clean Blender process for verification and preview.',flush=True)
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(SCRIPT),'--','inspect-render'],cwd=str(HERE),check=True)
