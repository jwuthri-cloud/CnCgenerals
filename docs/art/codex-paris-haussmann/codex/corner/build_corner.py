"""Paris_Corner. Run from this directory in factory Blender, in background mode."""
import bpy
import math, random, sys, struct, json, zlib, subprocess
from pathlib import Path
from array import array
from math import sin, cos, pi, exp, sqrt, hypot, floor
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
OUT = HERE / 'corner.glb'
NOTE = HERE / 'NOTES.md'
N = 1024
ROOT = 'Paris_Corner'
PARTS = ('Walls', 'Roof', 'Ironwork', 'Shops', 'Dome')
STONE, ZINC, IRON, DARK, TRIM = MATS = ('Stone','Zinc','Iron','Dark','Trim')
LEVELS = [(.50,.75),(.84,1.07),(1.17,1.38),(1.48,1.66)]
# Face coordinates run left to right when seen from the street.
SQ = sqrt(2)
FACES = [(-1,.55,[-.75,-.25,.25]),(-.185*SQ,.185*SQ,[0]),(-.55,1,[-.25,.25,.75])]
FBOX = [(0,432),(864,1024),(432,864)]
def wallx(i,s):
    a,b,_ = FACES[i]
    l,r = FBOX[i]
    return l+3+(s-a)/(b-a)*(r-l-6)
def wally(z):
    return 3+207*z

# Painted atlas. All addresses, including UVs, start at bottom left.
rgb = bytearray(N*N*3)
rng = random.Random(1869)
rand = rng.random
uniform = rng.uniform
def shade(c,v):
    return c[0]+v,c[1]+v,c[2]+v
def byte(a):
    return 0 if a<0 else 231 if a>231 else int(a)
def ink(x,y,c,t=1):
    k = (y*N+x)*3
    r,g,b = c
    if t<1:
        if t<=0: return
        r = rgb[k]+(r-rgb[k])*t
        g = rgb[k+1]+(g-rgb[k+1])*t
        b = rgb[k+2]+(b-rgb[k+2])*t
    rgb[k],rgb[k+1],rgb[k+2] = byte(r),byte(g),byte(b)
def rect(x,y,u,v,c,t=1):
    for j in range(max(0,round(y)),min(N,round(v))):
        for i in range(max(0,round(x)),min(N,round(u))):
            ink(i,j,c,t)
def stroke(x,y,u,v,w,c,t=1):
    d,e=u-x,v-y
    f=1/max(.00001,d*d+e*e)
    r=.5*w+.5
    for j in range(max(0,int(min(y,v)-r)),min(N,int(max(y,v)+r+1))):
        for i in range(max(0,int(min(x,u)-r)),min(N,int(max(x,u)+r+1))):
            q=min(1,max(0,((i-x)*d+(j-y)*e)*f))
            a=r-hypot(i-x-q*d,j-y-q*e)
            if a>0: ink(i,j,c,t*min(1,a))
def path(pts,w,c,t=1):
    for a,b in zip(pts,pts[1:]):
        stroke(*a,*b,w,c,t)
def poly(pts,c,t=1):
    for y in range(max(0,int(min(p[1] for p in pts))),min(N,int(max(p[1] for p in pts))+1)):
        xs=sorted(x+(u-x)*(y+.5-j)/(k-j) for (x,j),(u,k) in zip(pts,pts[1:]+pts[:1]) if min(j,k)<=y+.5<max(j,k))
        for a,b in zip(xs[::2],xs[1::2]):
            for i in range(max(0,round(a)),min(N,round(b))): ink(i,y,c,t)
def stain(x,y,rx,ry,c,t=.55,rough=.25):
    for j in range(max(0,int(y-ry)),min(N,int(y+ry)+1)):
        b=((j-y)/ry)**2
        for i in range(max(0,int(x-rx)),min(N,int(x+rx)+1)):
            a=1-((i-x)/rx)**2-b
            if a>0: ink(i,j,c,t*a*a*(1+rough*noise[N*j+i]/18))
def weather_noise():
    # Low, medium, and fine mottling, with elongated rain washes.
    a = [0.]*(N*N)
    for sx,sy,amp in [(57,65,14),(24,23,10),(8,10,7),(3,4,5),(2,26,5),(1,1,3)]:
        nx=N//sx+2
        prev=[uniform(-amp,amp) for _ in range(nx)]
        for row in range(0,N,sy):
            nxt=[uniform(-amp,amp) for _ in range(nx)]
            v0=[prev[x//sx]+(prev[x//sx+1]-prev[x//sx])*(x%sx)/sx for x in range(N)]
            diff=[(nxt[x//sx]+(nxt[x//sx+1]-nxt[x//sx])*(x%sx)/sx-v0[x])/sy for x in range(N)]
            for j in range(min(sy,N-row)):
                k=(row+j)*N
                for x in range(N): a[k+x]+=v0[x]+diff[x]*j
            prev=nxt
    return a

def stonework():
    soot=(62,57,48)
    for face,(a,b,bays) in enumerate(FACES):
        left,right=FBOX[face]
        for y in range(400):
            z=(y-3)/207
            value=-62*max(0,1-z/.325)**1.3
            for top,depth in [(.44,30),(.77,40),(1.41,40),(1.72,13),(1.80,38)]:
                if top>=z: value-=depth*exp((z-top)*29)
            for x in range(left,right):
                v=value+.86*noise[y*N+x]-22*exp(-min(x-left,right-1-x)/5)
                ink(x,y,(213+v,201+.96*v,174+.8*v))
        # Broken ashlar bond, more deeply tooled grooves along the ground floor.
        for bottom,top,rows in [(.04,.44,5),(.47,.80,3),(.80,1.13,3),(1.13,1.44,3),(1.44,1.72,3),(1.72,1.80,1)]:
            heavy=bottom<.4
            h=(top-bottom)*207/rows
            for j in range(rows):
                yy=wally(bottom)+j*h
                for x in range(left+int(35*(j%2)),right,71):
                    if x>left+2:
                        stroke(x,yy,x,yy+h,1.1,soot,.28 if heavy else .19)
                        stroke(x+1,yy,x+1,yy+h,.9,(224,212,187),.4)
                stroke(left+1,yy,right-2,yy,2.3 if heavy else 1.,soot,.60 if heavy else .28)
                stroke(left+1,yy+1.6,right-2,yy+1.6,1,(229,215,189),.67)
        def drip(x,h,length,width,amount):
            for j in range(int(length)):
                k=h-j
                if k<0: break
                for i in range(max(left,int(x-width)),min(right,int(x+width)+1)):
                    ink(i,k,soot,amount*(1-j/length)**1.5*max(0,1-abs(x-i)/width)*uniform(.62,1.12))
        for z in [.44,.77,1.41,1.72,1.80]:
            for j in range((right-left)//4):
                drip(uniform(left,right),int(wally(z)),uniform(5,45),uniform(.8,4.3),uniform(.08,.44))
        for n,s in enumerate(bays):
            x=wallx(face,s)
            for j,(lo,hi) in enumerate(LEVELS):
                b0,b1=wally(lo),wally(hi)
                stain(x,b1,53,17,soot,.84)
                stain(x,b0-4,54,13,soot,.57)
                for side in (-1,1):
                    xx=x+side*34
                    stain(xx,(b0+b1)/2,12,38,soot,.32)
                    for k in range(6):
                        drip(xx+uniform(-6,6),int(b0)-3,uniform(9,32),uniform(1,3),uniform(.17,.55))
                for k in range(12):
                    drip(x+uniform(-39,39),int(b0)-2,uniform(4,19),uniform(1,4),.25)
                # Soot above a few blown-out heads.
                if (face,n,j) in [(0,1,1),(2,0,2),(1,0,0)]:
                    stain(x-6,b1+4,50,34,(45,41,33),.80,.56)
                    for k in range(14):
                        stain(x+uniform(-34,30),b1+uniform(-5,17),uniform(2,13),uniform(7,24),soot,.31)
        for k in range(14 if face!=1 else 6):
            x,y=uniform(left+12,right-12),uniform(24,369)
            for q in range(rng.randint(2,8)):
                i,j=x+uniform(-8,8),y+uniform(-9,9)
                r=uniform(.55,2.4)
                stain(i,j,r*2,r*2,soot,.50)
                stroke(i-r*.5,j+r*.55,i+r*.75,j+.2,r*.8,soot,.72)
                stroke(i-r*.4,j-.6*r,i+r*.3,j-r*.82,.7,(217,198,166),.6)
    detail=random.Random(38)
    for face,s,z in [(0,-.49,.98),(0,-.026,1.25),(0,.424,.6),(2,.48,1.56),(1,-.17,.35)]:
        x,y=wallx(face,s),wally(z)
        stain(x,y,24,36,(58,51,44),.49,.65)
        for j in range(12):
            a,b=x+detail.uniform(-14,12),y+detail.uniform(-22,21)
            size=detail.uniform(.6,3.8)
            stain(a,b,size*2.2,size*2.2,soot,.72)
            poly([(a-size,b+.4*size),(a+.8*size,b+size),(a+size,b-.4*size),(a,b-size*.62)],
                 (73,63,50),.74)
            stroke(a,b-size*.62,a+size,b-.4*size,.84,(207,179,144))

def zincwork():
    # Flat sheets with folded edges and occasional short transverse lap joints.
    for y in range(400,832):
        for x in range(432):
            n=noise[y*N+x]
            band=(x-3)*1.62/426/.08
            col=floor(band)
            row=(y-403+int(63*cos(col*4.7)))%94
            seam=(band-col)*21
            v=n*.9+sin(col*27)*6+3*sin(2.5*seam)+4*cos(floor((y-403+int(63*cos(col*4.7)))/94)*3.4+col)
            v+= -44 if seam<1.25 else 23 if seam<2.6 else -12 if seam<4 else 0
            v+= -27 if row==0 else 12 if row==1 else 0
            ink(x,y,shade((121,130,138),v))
    def flatxy(x,y):
        return (3+426*(x+1)/1.62,403+426*(y+.62)/1.62)
    for x,y in [(-.5,.2),(.2,.5),(.58,-.58)]:
        a,b=flatxy(x,y)
        for j in range(48):
            t=rand()
            stain(a-t*57+uniform(-19,20),b+t*45+uniform(-16,16),uniform(13,47),uniform(9,45),(39,37,35),(.33-.25*t)*(.52 if x>0 else 1),.61)
        stain(a,b,67,56,(24,26,26),.76)
    # Lower and upper courses of standing seam roofing share the same cut.
    for y in range(400,624):
        h=(y-403)/306
        for x in range(432,N):
            u=(x-435)/23.2
            s=(u-floor(u))*23.2
            v=noise[y*N+x]*1.04+6*cos(floor(u)*12.97)+3*sin(s*.31)
            v+= -53 if s<1.6 else 25 if s<3 else -12 if s<4.5 else 0
            v-=max(0,1-abs(h-.469)*32)*36+max(0,1-h*15)*24
            ink(x,y,shade((118,127,136),v))
    for x in [507.5,652.5,797.5,942.5]:
        stain(x,451,45,84,(43,42,40),.59)
        for j in range(17):
            stain(x+uniform(-26,26),uniform(421,524),uniform(2,10),uniform(17,42),(32,34,35),.29)
    for x,y in [(596,531),(939,463)]:
        for j in range(46):
            stain(x+uniform(-34,36),y+uniform(-28,30),uniform(8,32),uniform(11,46),(34,32,31),.28,.65)
    # Water collects at folded sheet edges. Soot washes away from the two
    # stacks in the same wind direction, breaking up the expanse of zinc.
    detail=random.Random(238)
    rf=detail.uniform
    for x,y in [(-.5,.2),(.2,.5)]:
        a,b=flatxy(x,y)
        for j in range(110):
            u=rf(0,1)
            v=.18*(1-u)**.6
            stain(a-122*u+rf(-18,16),b+69*u+rf(-13,12),rf(5,29),rf(5,28),(36,36,35),v,.8)
        for j in range(15):
            stain(a+rf(-28,28),b-23,rf(1,4),rf(5,30),(45,46,43),.40)
    for j in range(112):
        x=rf(15,405)
        y=rf(456,774)
        stain(x,y,rf(4,22),rf(20,54),(61,65,64),rf(.07,.26))
    for j in range(55):
        x=rf(86,145)
        y=rf(460,490)+.49*(x-120)
        stain(x,y,rf(6,30),rf(7,35),(32,32,32),rf(.055,.31),.94)
    for j in range(20):
        x=3+j*426*.08/1.62
        for y in range(406,821,47):
            stroke(x+1.5,y,x+1.5,y+1,1.6,(52,54,52),.82)
        stain(x+5,410,8,rf(20,45),(60,65,66),.45)
        stain(422,414+20*j,rf(10,40),10,(55,58,55),.32)
    for y in range(400,832):
        for x in range(432 if y>=624 else 1024):
            if x<432:
                edge=min(y-400,432-x)
                amt=.11+.22*exp(-edge/6)
            else:
                amt=.048+.26*exp(-(624-y)/6)+.16*exp(-(y-400)/10)
            ink(x,y,(32,35,37),amt)

def pane(x,y,w,h,broken=False):
    # Cool, very dark reflected sky, shadow from the lintel, broken glass silhouettes.
    g=uniform(-8,9)
    rect(x,y,x+w,y+h,shade((47,55,61),g))
    for j in range(h):
        v=18*j/h-5-21*exp((j-h+1)*.32)
        rect(x,y+j,x+w,y+j+1,shade((48,56,61),g+v))
    poly([(x,y+h*.48),(x+w,y+h*.69),(x+w,y+h*.88),(x,y+h*.74)],(117,133,144),uniform(.03,.23))
    rect(x,y,x+2,y+h,(19,24,25),.7)
    if broken:
        hole=(9,12,13)
        if rand()<.20:
            rect(x,y,x+w,y+h,hole)
            return
        pts=[]
        for j in range(15):
            a=2*pi*j/15
            r=uniform(.44,.87) if j%2==0 else uniform(.2,.48)
            pts.append((x+w*min(.99,max(.01,.48+cos(a)*r)),y+h*min(.99,max(.01,.54+sin(a)*r))))
        for i in [2,6,10]:
            a,b=pts[i]
            path([(x+w*.5,y+h*.5),(a,b),(x+(w-1 if a>x+w/2 else 1),y+(h-1 if b>y+h/2 else 1))],.85,(19,24,24))
        poly(pts,hole)
        path(pts[3:7],.9,(140,149,144),.75)
def plank(x,y,w,h,dy):
    pts=[(x,y),(x+w,y+dy),(x+w,y+h+dy),(x,y+h)]
    poly([(a,b-2) for a,b in pts],(16,16,14))
    poly(pts,shade((122,109,89),uniform(-15,12)))
    for i in range(int(h*1.7)):
        a,b=sorted([rand(),rand()])
        s=uniform(0,h)
        stroke(x+w*a,y+s+a*dy,x+w*b,y+s+b*dy,.85,(59,51,42),.4)
    stroke(x,y+h,x+w,y+h+dy,1.2,(183,166,137))
    for i in [.078,.91]:
        stroke(x+w*i,y+dy*i+h/2,x+w*i+.4,y+dy*i+h/2,2,(43,38,32))
def joinery():
    for i in range(7):
        left=432+i*80
        right=left+(80 if i<6 else 56)
        rect(left,624,right,728,(50,47,39))
        x,y,w,h=left+4,628,right-left-8,96
        rect(x,y,x+w,y+h,shade((146,137,115),-19*(i%3)))
        rect(x+3,y+2,x+w-3,y+h-2,(32,35,32))
        for col in range(2):
            for row in range(3):
                u,v=x+4+col*(w//2-3),y+4+row*30
                pane(u,v,w//2-6,27,rand()<[.02,.27,.52,.48,.27,.75,.31][i])
                stroke(u-1,v-1,u+w//2-7,v-1,1.2,(173,166,144))
                stroke(u-1,v,u-1,v+27,1,(141,136,117))
        rect(x+w//2-2,y+2,x+w//2+1,y+94,(143,133,109))
        rect(x+w//2-2,y+2,x+w//2-1,y+94,(187,176,151))
        if i==3:
            for j in range(3): plank(x,y+5+j*19,w-1,14,11)
            plank(x+1,y+75,w-3,11,-28)
        if i==5:
            plank(x,y+23,w-1,10,27)
            plank(x,y+62,w-1,13,-18)
    # Louvered timber shutters.
    rect(968,624,1024,728,(57,57,47))
    rect(971,627,1021,725,(103,106,88))
    rect(976,631,1016,721,(49,55,50))
    for j in range(633,720,5):
        rect(977,j,1015,j+3,shade((100,105,91),uniform(-9,9)))
        rect(977,j+2,1015,j+3,(133,134,112))
    for j in [640,675,712]:
        rect(973,j-2,1019,j+2,(68,71,62))
    # Two plate glass patterns, a double entrance and a barred ground floor window.
    for j in range(4):
        X=432+148*j
        wood=(41,50,45) if j!=3 else (102,99,82)
        rect(X,728,X+148,832,(24,31,30))
        x,y=X+5,733
        rect(x,y,x+138,y+94,wood)
        cols=[3,3,2,4][j]
        w=132//cols
        for i in range(cols):
            xx=x+3+i*w
            bottom=y+(16 if j!=3 else 5)
            pane(xx+3,bottom,w-6,y+69-bottom,(j==1 and i!=0) or (j==0 and i==0) or (j==3 and i==1))
            pane(xx+3,y+74,w-6,16,(j+i)%5==0)
            for yy in (bottom-1,y+73):
                stroke(xx+2,yy,xx+w-4,yy,1.2,(138,129,100))
            stroke(xx+1,bottom,xx+1,y+68,1.1,(101,104,86))
            if j!=3:
                rect(xx+2,y+3,xx+w-3,y+12,(21,28,25))
                rect(xx+4,y+5,xx+w-5,y+11,(56,64,52))
            else:
                for k in range(2):
                    rect(xx+7+14*k,bottom,xx+10+14*k,y+62,(28,33,30))
        if j==2:
            rect(x+64,y,x+74,y+72,(28,33,30))
            for xx in (x+61,x+77):
                stroke(xx,y+31,xx,y+45,2.2,(170,137,76))
                rect(xx-1,y+51,xx+2,y+68,(65,68,53))
        if j==1: plank(x+43,y+26,91,10,13)
        if j==3:
            for yy in (y+20,y+56):
                rect(x+4,yy,x+134,yy+3,(32,38,34))
# Atlas rectangles are specified in pixels inside the padding.
PLAIN=(227,835,317,925)
AGED=(227,972,317,1021)
EAVE=(227,931,317,966)
METAL=(803,835,925,957)
PEDIMENT=(803,963,925,1021)
BRICKS=(515,835,669,925)
POTS=(515,931,589,1021)
DRUM=(595,931,669,1021)
CAP=(675,835,797,1021)
IRON_PANEL=(4,835,220,877)
DENTILS=(4,883,220,909)
SIGN=(4,915,220,949)
CLOTH=(4,971,220,1021)
HEM=(4,955,220,971)
SHUTTER=(971,627,1021,725)
DORM_GLASS=(915,627,965,725)
JAMB,SILL,LINTEL,CROWN,LEDGE,SHOP_POST,PILASTER,ZROLL=[(323+i*24,836,341+i*24,1020) for i in range(8)]
colors=[(45,51,47),(24,29,27),(78,83,72),(86,83,73),(154,143,119),(190,180,156),
        (111,105,89),(206,194,165),(92,100,106),(63,69,76),(134,143,150),(37,43,47),
        (21,22,21),(47,55,50),(125,102,69),(108,107,92),(71,57,48),(148,141,123)]
RAIL,BLACK,GREEN,GRIME,SHADOW,BLOCK,REVEAL,CREAM,SLATE,LEAD,TIN,SHADE,VOID,PAINT,BRASS,WOOD,TERRA,DRAB=[
    (934+i%3*32,838+i//3*32,954+i%3*32,858+i//3*32) for i in range(len(colors))]
def trims():
    # Forged scrolls on an opaque plate, repeated once per bay.
    rect(0,832,224,880,(93,93,77))
    for y in range(832,880):
        rect(0,y,224,y+1,shade((101,103,86),-23*cos((y-832)*pi/24)))
    black=(27,32,29)
    for y in (835,840,872,877):
        rect(0,y-1,224,y+1,black)
    for k in range(6):
        x=4+36*k
        for dx in [0,18,36]:
            stroke(x+dx,835,x+dx,877,2.3 if dx==18 else 3,black)
            stroke(x+dx+1,842,x+dx+1,869,.7,(98,95,75))
        for sign in [-1,1]:
            for d in [-1,1]:
                pts=[]
                for j in range(25):
                    t=j/24
                    r=8.2-6.8*t
                    pts.append((x+18+sign*(8-r*cos(7.1*t)),856+d*(8+r*sin(7.1*t))))
                path(pts,2.15,black)
        path([(x+18,848),(x+24,856),(x+18,864),(x+12,856),(x+18,848)],2.5,black)
        stroke(x+18,854,x+18,858,3,(53,53,42))
        stroke(x+18,839,x+18,841,4.4,black)
    rect(0,880,224,912,(116,107,89))
    rect(0,883,224,887,(181,170,146))
    for x in range(5,220,24):
        rect(x,888,x+16,909,(85,78,64))
        rect(x,891,x+14,907,(195,183,157))
        rect(x,903,x+14,907,(149,136,109))
        rect(x,891,x+14,893,(218,209,179))
    rect(0,912,224,952,(29,36,32))
    for h,c in [(4,(68,74,60)),(6,(25,32,31)),(8,(140,116,72)),(9,(45,56,50))]:
        rect(h,912+h,224-h,952-h,c)
    # Sun-faded madder and flax, sepia selvedge, rain at the folds.
    for x in range(224):
        s=(x-4)%54
        for y in range(952,1024):
            c=(145,72,55) if s<29 else (189,166,127)
            if s in (3,24,32,51): c=(119,77,54)
            v=10*sin(s*pi/27)+noise[y*N+x]-.32*abs(y-995)
            if y in [958,959,971]: v-=38
            if y in [960,972]: v+=16
            ink(x,y,shade(c,v))
    for i in range(40):
        stain(uniform(4,219),uniform(958,986),uniform(2,8),uniform(4,14),(61,39,33),.39)
    for x in range(224,320):
        for y in range(832,1024):
            ink(x,y,shade((203,192,166) if y<928 else (150,141,119),noise[y*N+x]*.96))
    for x in range(224,320):
        for y in range(928,969):
            a=(x-226)%45
            v=noise[y*N+x]*.81-42*exp((y-968)/7)
            if a==0: v-=48
            if a==1: v+=15
            if y in (932,933,939): v-=29
            if y in (934,940): v+=19
            ink(x,y,shade((187,176,151),v))
    for x in (229,246,269,271,274,306):
        stain(x,956,4,14,(68,66,56),.43)
    # Moulding profiles, from left to right across the short dimension.
    for i,(c,profile) in enumerate([
        ((197,186,161),[-45,12,13,-18,-25,-5,2,3,3,4,6,6,10,0,-28,-36,9,5,-17]),
        ((185,174,148),[-42,-40,-6,9,7,-18,-32,-7,5,7,7,8,8,9,13,14,-9,7,12]),
        ((190,178,150),[-45,4,11,0,-37,-28,-17,0,1,1,-4,-13,-29,-31,-3,9,20,12,1]),
        ((191,179,151),[-45,-12,12,14,7,-20,-37,-13,-5,4,8,11,-19,-25,-11,20,22,9,1]),
        ((173,161,139),[-47,-36,-5,6,13,-19,-31,-12,13,15,14,16,14,11,10,-8,-22,5,12]),
        ((39,49,43),[-12,-20,16,21,-17,-10,6,6,8,2,-2,-3,-12,-11,-7,15,18,8,-16]),
        ((197,186,160),[-31,8,13,-22,-8,2,3,4,4,4,4,4,3,3,-9,-22,8,14,-9]),
        ((107,116,124),[-42,-36,-16,8,16,20,21,24,22,20,18,14,9,0,-11,-17,-24,-33,-34])]):
        for x in range(24):
            for y in range(832,1024):
                X=320+24*i+x
                v=profile[min(18,max(0,x-3))]+noise[y*N+X]*.58
                if i==6 and (y-836)%12==0: v-=23
                if i in (3,4) and (y-836)%46==0: v-=28
                ink(X,y,shade(c,v))
    # Weathered masonry, chimney pots, turret drum and standing ribs.
    for y in range(832,928):
        for x in range(512,672):
            b=(y-834)//16
            v=noise[y*N+x]-max(0,y-898)*1.45
            if (x-512+21*(b%2))%43==0 or (y-834)%16==0: v-=34
            if (y-834)%16==1: v+=14
            ink(x,y,shade((177,155,130),v))
    for x in range(512,592):
        for y in range(928,1024):
            v=noise[y*N+x] - max(0,y-992)*1.8
            if 1002<=y<=1010: v+=20
            if y in (998,999): v-=20
            ink(x,y,shade((105,72,55),v))
    rect(592,928,672,1024,(94,101,105))
    for y in [932,938,1009,1018]:
        rect(592,y,672,y+4,(41,49,52))
    for rx,ry,c in [(30,34,(43,49,50)),(27,31,(161,157,136)),(22,27,(80,80,71)),(19,22,(33,40,43))]:
        for j in range(-ry,ry+1):
            r=rx*sqrt(1-(j/ry)**2)
            rect(632-r,976+j,632+r+1,977+j,c)
    for y in range(832,1024):
        for x in range(672,800):
            s=abs(x-736)
            v=noise[y*N+x]+11*cos(s*.052)-.21*(1023-y)
            if s>=57: v=24
            if 52<=s<57: v=-46
            if s<2: v-=24
            if 2<=s<5: v+=14
            ink(x,y,shade((115,129,135),v))
    for y in range(832,960):
        for x in range(800,928):
            ink(x,y,shade((107,117,126),noise[y*N+x]))
    rect(800,960,928,1024,(76,81,80))
    for k,c in [(0,(176,165,142)),(7,(88,83,72)),(10,(146,138,121)),(15,(176,165,143))]:
        poly([(803+2*k,963+k*.45),(925-2*k,963+k*.45),(864,1021-k)],c)
    for i,c in enumerate(colors):
        x,y=928+32*(i%3),832+32*(i//3)
        rect(x,y,x+32,y+32,c)
    for y in range(624,1024):
        for x in range(432 if y<832 else 0,1024):
            k=(y*N+x)*3
            v=noise[k//3]*.31
            for j in range(3): rgb[k+j]=byte(rgb[k+j]+v)

def paint():
    global noise
    noise=weather_noise()
    stonework()
    zincwork()
    joinery()
    trims()
    del noise
    # A lossless temporary source lets Blender perform just one JPEG encode.
    def chunk(key,data):
        return struct.pack('>I',len(data))+key+data+struct.pack('>I',zlib.crc32(key+data))
    data=b''.join(b'\0'+rgb[y*3*N:(y+1)*3*N] for y in reversed(range(N)))
    png= b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',N,N,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data,3))+chunk(b'IEND',b'')
    source=HERE/'_corner_atlas.png'
    source.write_bytes(png)
    return source

# Geometry. Mesh faces carry atlas coordinates in pixels until final assembly.
class Batch:
    def __init__(self):
        self.xyz=[]
        self.index={}
        self.faces=[]
        self.uvs=[]
        self.material=[]
    def vertex(self,p):
        p=tuple(round(k,7) for k in p)
        if p not in self.index:
            self.index[p]=len(self.xyz)
            self.xyz.append(p)
        return self.index[p]
    def add(self,pts,tex,mat=STONE):
        if isinstance(tex[0],(float,int)):
            a,b,c,d=tex
            if len(pts)==4: uv=[(a,b),(c,b),(c,d),(a,d)]
            elif len(pts)==3: uv=[(a,b),(c,b),((a+c)/2,d)]
            else: uv=[((a+c)/2+(c-a)*.49*cos(2*pi*j/len(pts)),(b+d)/2+(d-b)*.49*sin(2*pi*j/len(pts))) for j in range(len(pts))]
        else: uv=tex
        indices=[]
        texcoords=[]
        for p,t in zip(pts,uv,strict=True):
            v=self.vertex(p)
            if v not in indices:
                indices.append(v)
                texcoords.append((t[0]/N,t[1]/N))
        if len(indices)<3: return
        self.faces.append(indices)
        self.uvs.extend(texcoords)
        self.material.append(mat)
    def finish(self,name,parent,materials):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.xyz,[],self.faces)
        mesh.update()
        layer=mesh.uv_layers.new(name='Paris')
        layer.uv.foreach_set("vector",array('f',(v for pair in self.uvs for v in pair)))
        names=[m for m in MATS if m in self.material]
        for m in names: mesh.materials.append(materials[m])
        for f,m in zip(mesh.polygons,self.material):
            f.material_index=names.index(m)
        assert not mesh.validate(verbose=True)
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent=parent
        print(name,len(mesh.loop_triangles),'triangles')
W,R,I,S,D = batches = [Batch() for _ in PARTS]

def point(i,s,d,z):
    if i==0: return (s,d-1,z)
    if i==2: return (1-d,s,z)
    return (.735+(s+.08-d)/SQ,-.735+(s-.08+d)/SQ,z)
def ends(i,d):
    off=.08-d
    return [(-1,.55+off),(-.185*SQ,.185*SQ),(-.55-off,1)][i]
def cornerpoint(i,s,d,z):
    if i==1: d=.08+(d-.08)*SQ
    return point(i,s,d,z)
def across(t):
    a,b,c,d=t
    return [(a,b),(a,d),(c,d),(c,b)]
def cut(t,a,b,c,d):
    x,y,u,v=t
    return (x+a*(u-x),y+b*(v-y),x+c*(u-x),y+d*(v-y))
def front(group,i,a,b,d,z,h,tex,mat=STONE):
    group.add([point(i,s,d,y) for s,y in [(a,z),(b,z),(b,h),(a,h)]],tex,mat)

def block(group,i,x0,x1,d,back,z,h,tex,edge,mat=STONE,omit='',top=None):
    outline=[(x0,z),(x1,z),(x1,h),(x0,h)]
    f=[point(i,x,d,y) for x,y in outline]
    b=[point(i,x,back,y) for x,y in outline]
    group.add(f,tex,mat)
    for j,k in enumerate('brtl'):
        if k in omit: continue
        n=(j+1)%4
        group.add([f[j],b[j],b[n],f[n]],top if k=='t' and top else edge,mat)
    if 'a' not in omit: group.add(b[::-1],edge,mat)
def profile(group,rows,tex,mat=STONE,repeats=None,cap=SHADOW,extent=None,mitre=False):
    # One watertight-ended run through two mitres. At the outer slab edge
    # transition the last few cm from 0.01 to the specified chamfer endpoint.
    def coord(i,d,z,r):
        a,b=ends(i,d)
        if extent:
            if i==0: a=extent[0]
            if i==2: b=extent[1]
        if mitre and i==1: d=max(0,d-.01)
        if mitre and i!=1 and (r==1 if i==0 else r==0):
            d=max(0,d-.01)
            a,b=ends(i,d)
        return cornerpoint(i,a+(b-a)*r,d,z)
    for i in range(3):
        for j,uv in enumerate(tex):
            d,z=rows[j]
            e,h=rows[j+1]
            count=1 if not repeats or j not in repeats or i==1 else repeats[j]
            for k in range(count):
                u=k/count
                v=(k+1)/count
                splits=[u,v]
                if mitre and i!=1 and min(d,e)<.04:
                    t=.945 if i==0 else .055
                    if u<t<v: splits.insert(1,t)
                for l,r in zip(splits,splits[1:]):
                    q=uv
                    if len(splits)>2 and isinstance(uv[0],(int,float)):
                        q=cut(uv,(l-u)*count,0,(r-u)*count,1)
                    group.add([coord(i,d,z,l),coord(i,d,z,r),coord(i,e,h,r),coord(i,e,h,l)],q,mat)
    group.add([coord(0,d,z,0) for d,z in rows],cap,mat)
    group.add([coord(2,d,z,1) for d,z in reversed(rows)],cap,mat)

def courses():
    profile(W,[(.08,0),(.06,0),(.06,.04),(.08,.04)],[GRIME,AGED,SHADOW],cap=AGED)
    profile(W,[(.08,.44),(.05,.44),(.05,.47),(.08,.47)],[REVEAL,across(LEDGE),BLOCK])
    profile(W,[(.08,1.717),(.065,1.717),(.065,1.735),(.08,1.735)],[SHADOW,across(SILL),CREAM])
    profile(W,[(.08,1.80),(.055,1.80),(.055,1.818),(.032,1.818),(.032,1.855),(.012,1.864),(.012,1.876),(0,1.876),(0,1.90),(.08,1.90)],
            [REVEAL,across(SILL),REVEAL,DENTILS,SHADOW,BLOCK,REVEAL,across(CROWN),EAVE],repeats={3:3,7:2,8:3})
    for z in (.80,1.44):
        profile(W,[(.08,z-.03),(.01,z-.03),(.01,z),(.08,z)],
                [SHADOW,across(LEDGE),PLAIN],repeats={1:3,2:3},mitre=True)
        profile(I,[(.016,z),(.01,z),(.01,z+.082),(.016,z+.082),(.016,z)],
                [RAIL,IRON_PANEL,RAIL,RAIL],IRON,{1:3},RAIL,mitre=True)
        profile(I,[(.019,z+.082),(.01,z+.082),(.01,z+.09),(.019,z+.09),(.019,z+.082)],
                [BLACK,RAIL,GREEN,RAIL],IRON,cap=RAIL,mitre=True)
    for i,a,b in [(0,-1,-.96),(2,.96,1)]:
        for lo,hi in [(.04,.44),(.47,.77),(.80,1.41),(1.44,1.717),(1.735,1.80)]:
            block(W,i,a,b,.066,.08,lo,hi,PILASTER,SHADOW,omit='abt')

def console(i,x,z):
    z-=.03
    # Tapered pendant corbels beneath the stone balcony edge.
    l=[point(i,x-.021,d,z+y) for d,y in [(.08,-.064),(.055,-.052),(.026,-.018),(.026,0),(.08,0)]]
    r=[point(i,x+.021,d,z+y) for d,y in [(.08,-.064),(.055,-.052),(.026,-.018),(.026,0),(.08,0)]]
    W.add(l,SHADOW)
    W.add(r[::-1],SHADOW)
    for j,t in enumerate([REVEAL,PLAIN,across(SILL)]):
        W.add([l[j],r[j],r[j+1],l[j+1]],t)

def opening(group,i,x,width,lo,hi,depth,glass,wall=.08,material=DARK,edges=(BLOCK,SHADOW,GRIME,SHADOW)):
    # Cavity closed by the textured glass plane. The wall has a genuine cutout.
    a,b=x-width*.5,x+width*.5
    coords=[(a,lo),(b,lo),(b,hi),(a,hi)]
    inner=[point(i,s,depth,z) for s,z in coords]
    outer=[point(i,s,wall,z) for s,z in coords]
    group.add(inner,glass,material)
    for j,tex in enumerate(edges):
        k=(j+1)%4
        if j==0 and group==R: continue  # dormer sill already runs to the roof
        edge=[point(i,*args) for args in ((a,.08,lo),(b,.08,lo))] if j==0 else [outer[j],outer[k]]
        group.add(edge+[inner[k],inner[j]],tex,STONE if group!=S else TRIM)
def surround(i,x,z,h):
    a,b=x-.1,x+.1
    d=.069
    # A single architrave with a projecting square edge and a stepped painted face.
    for side in (-1,1):
        l,r=(a-.025,a) if side<0 else (b,b+.025)
        front(W,i,l,r,d,z,h,JAMB if side<0 else (341,836,323,1020))
        s=l if side<0 else r
        col=[point(i,s,d,z),point(i,s,d,h+.025),point(i,s,.08,h+.025),point(i,s,.08,z)]
        W.add(col if side<0 else col[::-1],BLOCK)
    front(W,i,a-.025,b+.025,d,h,h+.025,across(LINTEL))
    if z!=.84:
        W.add([point(i,s,p,h+.025) for s,p in [(a-.025,d),(b+.025,d),(b+.025,.08),(a-.025,.08)]],PLAIN)
    block(W,i,x-.14,x+.14,.047,.08,z-.025,z,across(SILL),SHADOW,omit='a',top=PLAIN)
    if z==.84:
        block(W,i,x-.15,x+.15,.038,.08,h+.025,h+.049,across(CROWN),SHADOW,omit='a',top=PLAIN)

def shell():
    panes=[[0,1,3,0],[2,5,0,1],[1,0,1,2],[2,0,1,0],[1,2,5,0],[3,0,1,2],[0,1,0,1]]
    shutters=[(0,2),(1,3),(),(2,),(0,3),(1,2),(0,2)]
    bay=-1
    for i,(a,b,xs) in enumerate(FACES):
        def surface(u,v,z,h):
            front(W,i,u,v,.08,z,h,(wallx(i,u),wally(z),wallx(i,v),wally(h)))
        widths=[(.26 if abs(s)>.6 else .39) for s in xs]
        prev=0
        for j,(z,h) in enumerate([(.04,.39)]+LEVELS):
            surface(a,b,prev,z)
            edge=a
            for x,w in zip(xs,widths if not j else [.20]*len(xs)):
                surface(edge,x-w*.5,z,h)
                edge=x+w*.5
            surface(edge,b,z,h)
            prev=h
        surface(a,b,prev,1.90)
        for x,width in zip(xs,widths):
            bay+=1
            if width==.26:
                opening(W,i,x,width,.04,.39,.11,(879,731,1021,829))
                block(W,i,x-.158,x+.158,.048,.08,.39,.426,across(LINTEL),SHADOW,omit='a')
            else:
                variant=[0,0,1,2,0,1,0][bay]
                u=432+148*variant
                opening(S,i,x,width,.04,.39,.102,(u+3,731,u+145,829),.08,edges=(WOOD,PAINT,BLACK,PAINT))
                for side in [-1,1]:
                    s=x+side*.212
                    block(S,i,s-.017,s+.017,.059,.08,.04,.365,SHOP_POST,PAINT,TRIM,'a')
            for j,(z,h) in enumerate(LEVELS):
                idx=panes[bay][j]
                t=432+80*idx
                opening(W,i,x,.20,z,h,.11,(t+3,627,t+77,725),.069,TRIM if idx in (3,5) else DARK)
                surround(i,x,z,h)
                if j in shutters[bay]:
                    for sign in (-1,1):
                        s=x+sign*.168
                        block(W,i,s-.041,s+.041,.063,.08,z+.003,h-.004,SHUTTER,WOOD,TRIM,'a')
            for z in [.80,1.44]:
                for dx in [-.155,.155]: console(i,x+dx,z)
    # The unadorned party walls duplicate the exact section of the roof.
    for i in [0,2]:
        s=-1 if i==0 else 1
        pts=[(.08,0),(.08,1.90),(.20,2.36),(.38,2.50),(2,2.50),(2,0)]
        if i==2: pts.reverse()
        W.add([point(i,s,d,z) for d,z in pts],[(228+(d-.08)*45,836+z*35) for d,z in pts])
    W.add([(-1,1,0),(.92,1,0),(.92,-.55,0),(.55,-.92,0),(-1,-.92,0)],SHADOW)

def cafe():
    profile(S,[(.08,.36),(.046,.36),(.046,.435),(.08,.435)],
            [BLACK,SIGN,GREEN],TRIM,{1:2},PAINT,(-.50,.50))
    # Segmented canvas with a continuous mitre, jagged cuts and a hanging edge.
    for bay,(i,left,right) in enumerate([(0,-.5,0),(0,0,None),(1,None,None),(2,None,0),(2,0,.5)]):
        def aw(u,t,drop=0):
            d=.073-.071*t
            a,b=ends(i,d)
            l=left if left!=None else a
            r=right if right!=None else b
            return cornerpoint(i,l+u*(r-l),d,.359-.069*t-drop)
        def tex(u,t):
            return 4+u*216,1021-50*t
        tears={0:[(.12,.41,.23)],1:[(.71,.59,.83)],2:[(.32,.48,.415),(.78,.74,.85)],4:[(.25,.64,.44)]}
        last=0
        for a,h,b in tears.get(bay,[])+[(1,1,1)]:
            if a>last:
                polyline=[(last,1),(a,1),(a,0),(last,0)]
                S.add([aw(*p) for p in polyline],[tex(*p) for p in polyline],TRIM)
                length=a-last
                cnt=max(1,round(length*6))
                for k in range(cnt):
                    u=last+length*k/cnt
                    v=last+length*(k+1)/cnt
                    drop=.023+uniform(-.002,.003)
                    if k==cnt-1 and a<1: drop+=.015
                    S.add([aw(u,1,.017),aw((u+v)/2,1,drop),aw(v,1,.017),aw(v,1),aw(u,1)],
                          [(4+216*u,959),(4+108*(u+v),955),(4+216*v,959),(4+216*v,971),(4+216*u,971)],TRIM)
            if a<1:
                mid=a+(b-a)*.38
                p=[(a,1),(mid,h),(b,1),(b,0),(a,0)]
                S.add([aw(*t) for t in p],[tex(*t) for t in p],TRIM)
            last=b

def height(d):
    if d<=.2: return 1.90+(d-.08)*.46/.12
    return min(2.50,2.36+(d-.20)*.14/.18)
def steep_v(d):
    return 403+306*(hypot(.12,.46)*min(1,(d-.08)/.12)+hypot(.18,.14)*max(0,(d-.2)/.18))

def roof():
    # Exact min of the two sections, clipped at the diagonal wall.
    for i in (0,2):
        sign=1 if i==0 else -1
        def sheet(section):
            pts=[(x*sign,d) for x,d in (section if sign==1 else section[::-1])]
            R.add([point(i,x,d,height(d)) for x,d in pts],[(435+290*(1+x),steep_v(d)) for x,d in pts],ZINC)
        sheet([(-1,.08),(.55,.08),(.67,.2),(-1,.2)])
        sheet([(-1,.2),(.67,.2),(.735,.265),(.62,.38),(-1,.38)])
        # Folded zinc roll following each slope break. Both ends die into the sheet.
        strips=[(.1968,0),(.20,.006),(.209,0)]
        for j in [0,1]:
            def rib(t,k):
                d,h=strips[k]
                u=(-1+(1+.47+d)*t)*sign
                return point(i,u,d,height(d)+(h if .0001<t<.9999 else 0))
            for a,b in [(0,.009),(.009,.991),(.991,1)]:
                p=[rib(a,j),rib(b,j),rib(b,j+1),rib(a,j+1)]
                R.add(p if sign==1 else p[::-1],across(ZROLL),ZINC)
    cutline=[(-.185*SQ,.08),(.185*SQ,.08),(.065*SQ,.20),(0,.265),(-.065*SQ,.20)]
    R.add([point(1,s,.08,height(d)) for s,d in cutline],[(651+290*s,steep_v(d)) for s,d in cutline],ZINC)
    R.add([(-.98,-.62,2.50),(.62,-.62,2.50),(.62,.98,2.50),(-.98,.98,2.50)],(8.26,403,429,823.74),ZINC)
    # A flush stone coping keeps both mating profiles precise.
    for pts in [[(-1,-.62),(-.98,-.62),(-.98,.98),(-1,1)],[(-1,1),(-.98,.98),(.62,.98),(.62,1)]]:
        R.add([(x,y,2.5) for x,y in pts],across(LEDGE),STONE)
    for i,(_,_,bays) in enumerate(FACES):
        for x in bays: dormer(i,x)
    chimney(-.50,.20)
    chimney(.20,.50)

def dormer(i,x):
    # Each base clears the .1061 depth of the lower slope at z=2.00.
    f=.102 if i!=1 else .052
    back=.197 if i!=1 else .084
    def p(s,d,z): return point(i,x+s,d,z)
    opening(R,i,x,.10,2.,2.24,f+.003,DORM_GLASS,f)
    for a,b in [(-.078,-.05),(.05,.078)]:
        front(R,i,x+a,x+b,f,2.,2.24,JAMB)
    front(R,i,x-.078,x+.078,f,2.24,2.26,across(LINTEL))
    for s in [-.078,.078]:
        quad=[p(s,f,2.),p(s,back,2.),p(s,back,2.270),p(s,f,2.270)]
        R.add(quad if s>0 else quad[::-1],METAL,ZINC)
    block(R,i,x-.09,x+.09,f-.014,back,1.977,2.,across(SILL),SHADOW,omit='a',top=PLAIN)
    # Hood with stone tympanum and a projecting folded zinc cap.
    R.add([p(-.092,f,2.26),p(.092,f,2.26),p(0,f,2.321)],PEDIMENT)
    for a,b,z,h in [(-.098,0,2.256,2.321),(0,.098,2.321,2.256)]:
        R.add([p(a,f-.016,z+.012),p(b,f-.016,h+.012),p(b,back,h+.012),p(a,back,z+.012)],METAL,ZINC)
        R.add([p(a,f-.016,z),p(b,f-.016,h),p(b,f-.016,h+.012),p(a,f-.016,z+.012)],across(ZROLL),ZINC)
        R.add([p(a,back,z),p(b,back,h),p(b,f-.016,h),p(a,f-.016,z)],LEAD,ZINC)
        s,alt=(a,z) if a else (b,h)
        q=[p(s,f-.016,alt),p(s,back,alt),p(s,back,alt+.012),p(s,f-.016,alt+.012)]
        R.add(q if s>0 else q[::-1],SLATE,ZINC)
    ridge=[(-.009,2.326),(0,2.34),(.009,2.326)]
    R.add([p(s,f-.017,z) for s,z in reversed(ridge)],TIN,ZINC)
    for (a,z),(b,h) in zip(ridge,ridge[1:]):
        R.add([p(a,f-.017,z),p(b,f-.017,h),p(b,back,h),p(a,back,z)],across(ZROLL),ZINC)

def box(group,x,y,w,d,z,h,tex,top,mat=STONE,base=False):
    q=[(x-w/2,y-d/2),(x+w/2,y-d/2),(x+w/2,y+d/2),(x-w/2,y+d/2)]
    for j,(a,b) in enumerate(q):
        u,v=q[(j+1)%4]
        group.add([(a,b,z),(u,v,z),(u,v,h),(a,b,h)],tex,mat)
    group.add([(a,b,h) for a,b in q],top,mat)
    if base: group.add([(a,b,z) for a,b in q[::-1]],SHADOW,mat)

def lathe(group,x,y,n,rings,textures,mat,captex,offset=0):
    def ring(r,z):
        return [(x+r*cos(offset+2*pi*i/n),y+r*sin(offset+2*pi*i/n),z) for i in range(n)]
    loops=[ring(r,z) for r,z in rings]
    for j,(lo,hi) in enumerate(zip(loops,loops[1:])):
        for k in range(n):
            m=(k+1)%n
            group.add([lo[k],lo[m],hi[m],hi[k]],textures[j],mat)
    if captex: group.add(loops[-1],captex,mat)

def chimney(x,y):
    box(R,x,y,.195,.135,2.495,2.515,LEAD,METAL,ZINC)
    box(R,x,y,.16,.10,2.511,2.698,BRICKS,GRIME)
    box(R,x,y,.18,.12,2.698,2.72,across(LEDGE),AGED,base=True)
    for s in [-.051,0,.051]:
        lathe(R,x+s,y,6,[(.019,2.718),(.022,2.79),(.022,2.80),(.014,2.80)],[POTS,TERRA,TERRA],TRIM,VOID,pi/6)

def turret():
    # A zinc-clad turret seated slightly through the hip. The annular ledges
    # and facets keep the silhouette readable with a short radial profile.
    x,y=.58,-.58
    lathe(D,x,y,12,[(.165,2.395),(.165,2.51),(.181,2.521),(.182,2.535),(.147,2.552),
                    (.134,2.616),(.095,2.674),(.038,2.708),(.018,2.723)],
          [DRUM,LEAD,across(ZROLL),cut(CAP,0,0,1,.1),cut(CAP,0,.1,1,.46),
           cut(CAP,0,.46,1,.72),cut(CAP,0,.72,1,.95),TIN],ZINC,LEAD,pi/12)
    lathe(D,x,y,8,[(.012,2.722),(.024,2.743),(.012,2.762),(0,2.799)],
          [SLATE,TIN,SLATE],ZINC,None,pi/8)

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def share_atlas():
    # The 5.3 exporter can emit identical texture descriptors for one image
    # and sampler. Coalesce just those descriptors, retaining the BIN chunk.
    data=OUT.read_bytes()
    size=struct.unpack_from('<I',data,12)[0]
    document=json.loads(data[20:20+size])
    textures=document['textures']
    if len(textures)==1: return
    assert all(t==textures[0] for t in textures)
    document['textures']=textures[:1]
    for m in document['materials']:
        m['pbrMetallicRoughness']['baseColorTexture']['index']=0
    encoded=json.dumps(document,separators=(',',':')).encode()
    encoded+=b' '*(-len(encoded)%4)
    payload=data[20+size:]
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(encoded)+len(payload),len(encoded),b'JSON')
    OUT.write_bytes(header+encoded+payload)

def export():
    source=paint()
    try:
        image=bpy.data.images.load(str(source))
        image.name='Paris_Atlas'
        image.colorspace_settings.name='sRGB'
        mats={}
        for label in MATS:
            m=bpy.data.materials.new(label)
            m.use_nodes=True
            m.use_backface_culling=False
            p=m.node_tree.nodes.get('Principled BSDF')
            p.inputs['Roughness'].default_value=.91
            p.inputs['Metallic'].default_value=0
            t=m.node_tree.nodes.new('ShaderNodeTexImage')
            t.image=image
            t.location=(-360,220)
            m.node_tree.links.new(t.outputs['Color'],p.inputs['Base Color'])
            mats[label]=m
        root=bpy.data.objects.new(ROOT,None)
        bpy.context.collection.objects.link(root)
        root.empty_display_type='PLAIN_AXES'
        root.empty_display_size=.2
        shell()
        courses()
        cafe()
        roof()
        turret()
        for name,batch in zip(PARTS,batches):
            batch.finish(name,root,mats)
        bpy.context.view_layer.update()
        status=bpy.ops.export_scene.gltf(filepath=str(OUT),check_existing=False,export_format='GLB',
             export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
             export_keep_originals=False,export_yup=True,export_apply=True,export_texcoords=True,
             export_normals=True,export_materials='EXPORT',export_cameras=False,export_lights=False,
             export_animations=False,export_skins=False,export_morph=False)
        assert 'FINISHED' in status
        share_atlas()
    finally:
        source.unlink(missing_ok=True)

def contract(actual,expected):
    assert len(actual)==len(expected) and all(abs(v-q)<2.e-5 for v,q in zip(actual,expected)),(actual,expected)

def section(positions,axis,value):
    # Inspect exported edges as lines in the depth-height plane, allowing
    # tessellation to split a straight edge into any number of pieces.
    found={}
    for name,points in positions.items():
        obj=bpy.data.objects[name]
        samples={}
        for k,v in enumerate(points):
            if abs(v[axis]-value)<.00001:
                d=v.y+1 if axis==0 else 1-v.x
                samples[k]=(d,v.z)
                if name=='Roof':
                    assert abs(height(d)-v.z)<.00002,(name,d,v.z)
        found[name]=[(samples[e.vertices[0]],samples[e.vertices[1]]) for e in obj.data.edges if all(i in samples for i in e.vertices)]
    def covers(name,a,b):
        d,z=b[0]-a[0],b[1]-a[1]
        def on(p):
            return abs((p[0]-a[0])*z-(p[1]-a[1])*d)<.00001*hypot(d,z)
        def coord(p): return ((p[0]-a[0])*d+(p[1]-a[1])*z)/(d*d+z*z)
        spans=sorted(sorted([coord(p),coord(q)]) for p,q in found[name] if on(p) and on(q))
        n=0
        for l,h in spans:
            if l<=n+.0001: n=max(n,h)
        assert n>=.9999,(axis,name,a,b,spans)
    def chain(name,pts):
        for a,b in zip(pts,pts[1:]): covers(name,a,b)
    chain('Roof',[(.08,1.90),(.20,2.36),(.38,2.50),(2,2.50)])
    chain('Walls',[(.08,1.80),(.055,1.80),(.055,1.818),(.032,1.818),(.032,1.855),
                   (.012,1.864),(.012,1.876),(0,1.876),(0,1.90),(.08,1.90)])
    chain('Walls',[(.08,.44),(.05,.44),(.05,.47),(.08,.47)])
    for z in (.80,1.44):
        chain('Walls',[(.08,z-.03),(.01,z-.03),(.01,z),(.08,z)])
        chain('Ironwork',[(.01,z),(.01,z+.09)])
    print('Party edge', 'x = -1' if axis==0 else 'y = +1', 'OK. Roof, cornice, string course, slabs and rails.')

def probe_surfaces(positions):
    """Test the imported envelope separately from the fittings that enter it."""
    verts=[]
    triangles=[]
    sheets=[]
    for name,points in positions.items():
        offset=len(verts)
        verts.extend(points)
        for tri in bpy.data.objects[name].data.loop_triangles:
            assert tri.area>0
            ids=tuple(offset+i for i in tri.vertices)
            triangles.append(ids)
            if name=='Roof' and all(abs(verts[i].z-height(min(1+verts[i].y,1-verts[i].x)))<.00001 for i in ids):
                sheets.append(ids)
    roof_tree=BVHTree.FromPolygons(verts,sheets,all_triangles=True)
    envelope=BVHTree.FromPolygons(verts,triangles,all_triangles=True)
    def samples(seed,count):
        gen=random.Random(seed)
        for _ in range(count):
            x,y=gen.uniform(-1,.92),gen.uniform(-.92,1)
            if x-y<1.47: yield x,y
    count=0
    for x,y in samples(8119,100000):
        hit=roof_tree.ray_cast((x,y,3),(0,0,-1))[0]
        assert hit is not None and abs(hit.z-height(min(1+y,1-x)))<.00001,(x,y,hit)
        count+=1
    checks=0
    gen=random.Random(439)
    for x,y in samples(563,10000):
        z=gen.uniform(.00001,1.89999)
        for ray in [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(1,-1,0),(0,0,-1),(0,0,1)]:
            start=(x,y,1.4) if ray[2] else (.85*x,.85*y,z)
            # Upward rays must reach the outward-facing roof, beyond any
            # embedded backs of dormer ledges, chimney feet or turret skirts.
            tree=roof_tree if ray[2]>0 else envelope
            hit,normal,_,_=tree.ray_cast(start,ray)
            assert hit is not None and normal.dot(Vector(ray))>0,(start,ray,hit)
            checks+=1
    for i,(_,_,bays) in enumerate(FACES):
        for x in bays:
            for z,h in LEVELS:
                origin=Vector(point(i,x,.50,(z+h)*.5))
                direction=Vector(point(i,x,.11,(z+h)*.5))-origin
                hit=envelope.ray_cast(origin,direction.normalized())[0]
                assert hit is not None and abs((origin-hit).length-.39)<.00001
    print('Passed',count,'mansard height samples,',checks,'interior rays and 28 window depth checks.')
    return count,checks

def verify():
    blob=OUT.read_bytes()
    magic,version,length,jlen,kind=struct.unpack_from('<4sIIII',blob)
    assert magic==b'glTF' and version==2 and len(blob)==length and kind==0x4e4f534a
    js=json.loads(blob[20:20+jlen])
    assert len(js['images'])==len(js['textures'])==1 and len(blob)<1500000
    image=js['images'][0]
    print('Image',image)
    assert 'bufferView' in image and 'uri' not in image and image['mimeType']=='image/jpeg'
    assert 'uri' not in js['buffers'][0]
    view=js['bufferViews'][image['bufferView']]
    assert blob[28+jlen+view.get('byteOffset',0):][:2]==b'\xff\xd8'
    assert not js.get('animations') and not js.get('cameras') and not js.get('extensions',{}).get('KHR_lights_punctual')
    for m in js['materials']:
        p=m['pbrMetallicRoughness']
        assert js['textures'][p['baseColorTexture']['index']]['source']==0
        assert .85<=p['roughnessFactor']<=.95 and p['metallicFactor']==0
        assert 'metallicRoughnessTexture' not in p and 'normalTexture' not in m
    bpy.ops.import_scene.gltf(filepath=str(OUT),import_pack_images=True)
    scene=bpy.context.scene
    assert {o.name for o in scene.objects}=={ROOT,*PARTS}
    root=scene.objects[ROOT]
    assert root.type=='EMPTY' and root.parent is None
    contract([v for row in root.matrix_world for v in row],[float(i%5==0) for i in range(16)])
    assert set(bpy.data.materials.keys())==set(MATS)
    atlas=next(n.image for n in bpy.data.materials[STONE].node_tree.nodes if n.type=='TEX_IMAGE')
    assert tuple(atlas.size)==(1024,1024)
    counts={}
    positions={}
    print(ROOT,'EMPTY, no parent, identity transform')
    for name in PARTS:
        o=scene.objects[name]
        assert o.type=='MESH' and o.parent==root
        counts[name]=len(o.data.loop_triangles)
        positions[name]=[o.matrix_world@v.co for v in o.data.vertices]
        print(name,'parent',o.parent.name,'triangles',counts[name])
        assert len(o.data.uv_layers)==1
    total=sum(counts.values())
    assert total<=3500
    assert total==sum(js['accessors'][p['indices']]['count']//3 for mesh in js['meshes'] for p in mesh['primitives'])
    pts=[v for group in positions.values() for v in group]
    lo,hi=[tuple(f(v[k] for v in pts) for k in range(3)) for f in (min,max)]
    print('Triangles',total,'Blender bounds',lo,hi,'bytes',length,'Materials',bpy.data.materials.keys())
    contract(lo,(-1,-1,0))
    contract(hi,(1,1,2.8))
    section(positions,0,-1)
    section(positions,1,1)
    samples,rays=probe_surfaces(positions)
    table='\n'.join(f'| `{k}` | `{ROOT}` | {n:,} |' for k,n in counts.items())
    NOTE.write_text(f"""# Paris corner

Built and verified with Blender {bpy.app.version_string}. The figures below come from a fresh factory-startup import of [corner.glb](corner.glb).

| Node | Parent | Triangles |
| --- | --- | ---: |
| `Paris_Corner` (empty) | None | 0 |
{table}
| **Total** | | **{total:,}** |

- The binary is **{length:,} bytes** ({length/1024:.1f} KiB). It contains no cameras, lights or animations.
- In Blender the measured bounds in tiles are `({lo[0]:.3f}, {lo[1]:.3f}, {lo[2]:.3f})` to `({hi[0]:.3f}, {hi[1]:.3f}, {hi[2]:.3f})`. In the Y-up GLB they are `(-1, 0, -1)` to `(1, 2.80, 1)`. The street fronts face glTF +Z and +X. The root has the identity transform at street level.
- {', '.join('`'+m+'`' for m in MATS)} share one 1024 × 1024 base-colour JPEG at quality 88. The single image is embedded in bufferView {image['bufferView']} ({view['byteLength']:,} bytes) with no URI. Roughness is 0.91 and metallic is 0.
- On both party edges (Blender x = −1 and y = +1), the imported roof follows (depth, height) through (0.08, 1.90), (0.20, 2.36), (0.38, 2.50) and (2.00, 2.50). The coping is flush. Checked the full cornice profile to (0, 1.90), string course, balcony slab faces and 0.09-high rails on both edges.
- All {samples:,} samples of the underlying roof matched the lower of the two mansard sections within 0.00001 tiles. All {rays:,} rays from inside the envelope reached a surface. The 28 upper windows measured 0.03 tiles deep at their centres.

## Modelling choices

The chamfer meets a zinc gable behind its dormer because the specified roof rises above the straight eaves there. The dome sits on the hip. The six straight-front dormer frames sit at depth 0.102 with glass at 0.105. This keeps the entire opening visible where the steep slope reaches depth 0.106 at height 2.00. The corner dormer projects from the zinc gable.

The building uses intersecting architectural parts and two-sided canvas. Glass damage, planks, louvres, chips and the iron pattern are painted into the atlas. Recesses, sills, hoods, corbels and tears in the canvas are modelled.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_corner.py` from this folder. The script paints the atlas, exports the mesh, launches a fresh Blender process to check the GLB, writes these notes and renders [preview.png](preview.png) from the imported asset. The camera looks down 50° from the crossing. Asphalt and lighting exist only in the render scene.
""",encoding='utf8')
    sys.stdout.flush()
    return pts

def preview(pts):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=10
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=2
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1200
    scene.render.resolution_y=1400
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=str(HERE/'preview.png')
    scene.view_settings.view_transform='Standard'
    scene.view_settings.exposure=0
    scene.world=bpy.data.worlds.new('Overcast')
    scene.world.use_nodes=True
    sky=scene.world.node_tree.nodes.get('Background')
    sky.inputs['Color'].default_value=(.79,.86,1,1)
    sky.inputs['Strength'].default_value=.55
    def light(name,loc,power,size,color):
        data=bpy.data.lights.new(name,'AREA')
        data.energy=power
        data.shape='DISK'
        data.size=size
        data.color=color
        ob=bpy.data.objects.new(name,data)
        scene.collection.objects.link(ob)
        ob.location=loc
        ob.rotation_euler=(Vector((0,0,1))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    light('Cloudbreak',(-3.8,-4.5,6.4),520,3.9,(1,.935,.83))
    light('Eastern sky',(4,2.3,5.2),195,4.8,(.84,.90,1))
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.001))
    ground=bpy.context.object
    m=bpy.data.materials.new('Asphalt')
    ground.data.materials.append(m)
    m.use_nodes=True
    nodes=m.node_tree.nodes
    links=m.node_tree.links
    p=nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value=.97
    noise_node=nodes.new('ShaderNodeTexNoise')
    noise_node.inputs['Scale'].default_value=38
    noise_node.inputs['Detail'].default_value=5
    noise_node.inputs['Roughness'].default_value=.77
    uv=nodes.new('ShaderNodeTexCoord')
    links.new(uv.outputs['Object'],noise_node.inputs['Vector'])
    ramp=nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(.059,.067,.076,1)
    ramp.color_ramp.elements[1].color=(.173,.185,.191,1)
    links.new(noise_node.outputs['Fac'],ramp.inputs['Fac'])
    contact=nodes.new('ShaderNodeAmbientOcclusion')
    contact.inputs['Distance'].default_value=.45
    contact.samples=3
    links.new(ramp.outputs[0],contact.inputs['Color'])
    links.new(contact.outputs['Color'],p.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.3
    bump.inputs['Distance'].default_value=.003
    links.new(noise_node.outputs['Fac'],bump.inputs['Height'])
    links.new(bump.outputs[0],p.inputs['Normal'])
    data=bpy.data.cameras.new('Crossing')
    camera=bpy.data.objects.new('Crossing',data)
    scene.collection.objects.link(camera)
    scene.camera=camera
    data.type='ORTHO'
    el=math.radians(50)
    az=math.radians(37)
    direction=Vector((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    rotation=(-direction).to_track_quat('-Z','Y')
    camera.rotation_euler=rotation.to_euler()
    local=[rotation.inverted()@v for v in pts]
    bounds=[(min(v[i] for v in local),max(v[i] for v in local)) for i in [0,1]]
    camera.location=rotation@Vector((sum(bounds[0])/2,sum(bounds[1])/2,10))
    data.ortho_scale=max((bounds[0][1]-bounds[0][0])*1400/1200,bounds[1][1]-bounds[1][0])*1.14
    bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    reset()
    if '--check-corner' in sys.argv:
        preview(verify())
    else:
        export()
        sys.stdout.flush()
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--check-corner'],cwd=HERE,check=True)
